-- Apply with the application stack stopped. This migration rewrites tenant
-- aggregate-root foreign keys across the active schema.
BEGIN;

-- A tenant is the aggregate root for every tenant-owned table. Keep metric-level
-- RESTRICT constraints intact, but make deleting the organization cascade to
-- every tenant row in one PostgreSQL statement.
DO $$
DECLARE
  schema_name TEXT := current_schema();
  constraint_row RECORD;
  tenant_table RECORD;
  new_constraint_name TEXT;
BEGIN
  FOR constraint_row IN
    SELECT child.relname AS table_name, constraint_item.conname AS constraint_name
    FROM pg_constraint constraint_item
    JOIN pg_class child ON child.oid = constraint_item.conrelid
    JOIN pg_namespace child_namespace ON child_namespace.oid = child.relnamespace
    JOIN pg_attribute child_column
      ON child_column.attrelid = child.oid
     AND child_column.attnum = constraint_item.conkey[1]
    WHERE constraint_item.contype = 'f'
      AND child_namespace.nspname = schema_name
      AND constraint_item.confrelid = format('%I.organizations', schema_name)::regclass
      AND array_length(constraint_item.conkey, 1) = 1
      AND child_column.attname = 'tenant_id'
      AND constraint_item.confdeltype <> 'c'
  LOOP
    EXECUTE format(
      'ALTER TABLE %I.%I DROP CONSTRAINT %I',
      schema_name,
      constraint_row.table_name,
      constraint_row.constraint_name
    );
    EXECUTE format(
      'ALTER TABLE %I.%I ADD CONSTRAINT %I FOREIGN KEY (tenant_id) '
      'REFERENCES %I.organizations(id) ON DELETE CASCADE',
      schema_name,
      constraint_row.table_name,
      constraint_row.constraint_name,
      schema_name
    );
  END LOOP;

  -- Formula dependencies and bridge memberships historically inherited tenant
  -- ownership only through composite metric FKs. Give every tenant table the
  -- same direct aggregate-root invariant. The platform price table is global
  -- configuration keyed by the platform pseudo-tenant and is intentionally
  -- excluded.
  FOR tenant_table IN
    SELECT columns.table_name
    FROM information_schema.columns columns
    JOIN information_schema.tables tables
      ON tables.table_schema = columns.table_schema
     AND tables.table_name = columns.table_name
    WHERE columns.table_schema = schema_name
      AND columns.column_name = 'tenant_id'
      AND tables.table_type = 'BASE TABLE'
      AND columns.table_name <> 'platform_billing_price_config'
      AND NOT EXISTS (
        SELECT 1
        FROM pg_constraint constraint_item
        JOIN pg_class child ON child.oid = constraint_item.conrelid
        JOIN pg_namespace child_namespace ON child_namespace.oid = child.relnamespace
        JOIN pg_attribute child_column
          ON child_column.attrelid = child.oid
         AND child_column.attnum = constraint_item.conkey[1]
        WHERE constraint_item.contype = 'f'
          AND child_namespace.nspname = schema_name
          AND child.relname = columns.table_name
          AND constraint_item.confrelid = format('%I.organizations', schema_name)::regclass
          AND array_length(constraint_item.conkey, 1) = 1
          AND child_column.attname = 'tenant_id'
          AND constraint_item.confdeltype = 'c'
      )
    ORDER BY columns.table_name
  LOOP
    new_constraint_name := LEFT(tenant_table.table_name, 34)
      || '_tenant_org_cascade_' || LEFT(md5(tenant_table.table_name), 8);
    EXECUTE format(
      'ALTER TABLE %I.%I ADD CONSTRAINT %I FOREIGN KEY (tenant_id) '
      'REFERENCES %I.organizations(id) ON DELETE CASCADE',
      schema_name,
      tenant_table.table_name,
      new_constraint_name,
      schema_name
    );
  END LOOP;
END;
$$;

CREATE OR REPLACE FUNCTION platform_tenant_data_counts(p_tenant_id UUID)
RETURNS JSONB
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
AS $$
DECLARE
  schema_name TEXT := current_schema();
  tenant_table RECORD;
  row_count BIGINT;
  counts JSONB := '{}'::JSONB;
BEGIN
  FOR tenant_table IN
    SELECT columns.table_name
    FROM information_schema.columns columns
    JOIN information_schema.tables tables
      ON tables.table_schema = columns.table_schema
     AND tables.table_name = columns.table_name
    WHERE columns.table_schema = schema_name
      AND columns.column_name = 'tenant_id'
      AND tables.table_type = 'BASE TABLE'
      AND columns.table_name <> 'platform_billing_price_config'
    ORDER BY columns.table_name
  LOOP
    EXECUTE format(
      'SELECT COUNT(*) FROM %I.%I WHERE tenant_id = $1',
      schema_name,
      tenant_table.table_name
    ) INTO row_count USING p_tenant_id;
    counts := counts || jsonb_build_object(tenant_table.table_name, row_count);
  END LOOP;
  RETURN counts;
END;
$$;

CREATE OR REPLACE FUNCTION platform_delete_tenant_data(
  p_tenant_id UUID,
  p_confirm_slug TEXT
)
RETURNS JSONB
LANGUAGE plpgsql
SECURITY INVOKER
AS $$
DECLARE
  tenant_row organizations%ROWTYPE;
  table_counts JSONB;
  auth_user_ids JSONB;
BEGIN
  IF p_tenant_id = '00000000-0000-0000-0000-000000000000'::UUID THEN
    RETURN jsonb_build_object('status', 'protected_platform_tenant', 'deleted', FALSE);
  END IF;

  SELECT * INTO tenant_row
  FROM organizations
  WHERE id = p_tenant_id
  FOR UPDATE;
  IF NOT FOUND THEN
    RETURN jsonb_build_object('status', 'not_found', 'deleted', FALSE);
  END IF;
  IF tenant_row.slug IS DISTINCT FROM p_confirm_slug THEN
    RETURN jsonb_build_object('status', 'confirmation_mismatch', 'deleted', FALSE);
  END IF;

  table_counts := platform_tenant_data_counts(p_tenant_id);
  SELECT COALESCE(jsonb_agg(id::TEXT ORDER BY id::TEXT), '[]'::JSONB)
  INTO auth_user_ids
  FROM users
  WHERE tenant_id = p_tenant_id;

  DELETE FROM organizations WHERE id = p_tenant_id;

  RETURN jsonb_build_object(
    'status', 'deleted',
    'deleted', TRUE,
    'tenant_id', tenant_row.id,
    'tenant_slug', tenant_row.slug,
    'tenant_name', tenant_row.name,
    'table_counts', table_counts,
    'auth_user_ids', auth_user_ids,
    'organization_deleted', 1
  );
END;
$$;

REVOKE ALL ON FUNCTION platform_tenant_data_counts(UUID)
  FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION platform_delete_tenant_data(UUID, TEXT)
  FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION platform_tenant_data_counts(UUID) TO service_role;
GRANT EXECUTE ON FUNCTION platform_delete_tenant_data(UUID, TEXT) TO service_role;

-- Deployment-time contract: no true tenant table may bypass the aggregate root
-- or use a non-cascading organization FK.
DO $$
DECLARE
  schema_name TEXT := current_schema();
  invalid_tables TEXT;
BEGIN
  SELECT string_agg(columns.table_name, ', ' ORDER BY columns.table_name)
  INTO invalid_tables
  FROM information_schema.columns columns
  JOIN information_schema.tables tables
    ON tables.table_schema = columns.table_schema
   AND tables.table_name = columns.table_name
  WHERE columns.table_schema = schema_name
    AND columns.column_name = 'tenant_id'
    AND tables.table_type = 'BASE TABLE'
    AND columns.table_name <> 'platform_billing_price_config'
    AND NOT EXISTS (
      SELECT 1
      FROM pg_constraint constraint_item
      JOIN pg_class child ON child.oid = constraint_item.conrelid
      JOIN pg_namespace child_namespace ON child_namespace.oid = child.relnamespace
      JOIN pg_attribute child_column
        ON child_column.attrelid = child.oid
       AND child_column.attnum = constraint_item.conkey[1]
      WHERE constraint_item.contype = 'f'
        AND child_namespace.nspname = schema_name
        AND child.relname = columns.table_name
        AND constraint_item.confrelid = format('%I.organizations', schema_name)::regclass
        AND array_length(constraint_item.conkey, 1) = 1
        AND child_column.attname = 'tenant_id'
        AND constraint_item.confdeltype = 'c'
    );

  IF invalid_tables IS NOT NULL THEN
    RAISE EXCEPTION 'Tenant tables without ON DELETE CASCADE organization FK: %',
      invalid_tables;
  END IF;
END;
$$;

COMMIT;
