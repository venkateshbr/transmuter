-- Bind Microsoft Graph consent to each Transmuter tenant while keeping the
-- multitenant SaaS application's credential environment-scoped.

BEGIN;

CREATE TABLE IF NOT EXISTS microsoft_graph_tenant_configs (
  tenant_id              UUID PRIMARY KEY REFERENCES organizations(id) ON DELETE CASCADE,
  provider               TEXT NOT NULL DEFAULT 'microsoft_graph'
    CHECK (provider = 'microsoft_graph'),
  entra_tenant_id        UUID NOT NULL,
  configured_by_user_id  UUID NOT NULL,
  created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  CONSTRAINT microsoft_graph_tenant_configs_tenant_user_fkey
    FOREIGN KEY (tenant_id, configured_by_user_id)
    REFERENCES users(tenant_id, id)
);

ALTER TABLE microsoft_graph_tenant_configs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "microsoft_graph_tenant_configs_select"
  ON microsoft_graph_tenant_configs;
CREATE POLICY "microsoft_graph_tenant_configs_select"
  ON microsoft_graph_tenant_configs
  FOR SELECT
  USING (tenant_id = current_tenant_id());

REVOKE ALL PRIVILEGES ON microsoft_graph_tenant_configs
  FROM PUBLIC, anon, authenticated;
GRANT SELECT (
  tenant_id,
  provider,
  entra_tenant_id,
  configured_by_user_id,
  created_at,
  updated_at
) ON microsoft_graph_tenant_configs TO authenticated;
GRANT ALL PRIVILEGES ON microsoft_graph_tenant_configs TO service_role;

-- Existing connections already contain a cryptographically verified Entra
-- directory and actor. Preserve those connections without trusting an old
-- environment-wide directory value.
INSERT INTO microsoft_graph_tenant_configs (
  tenant_id,
  provider,
  entra_tenant_id,
  configured_by_user_id,
  created_at,
  updated_at
)
SELECT
  connection.tenant_id,
  'microsoft_graph',
  connection.entra_tenant_id,
  connection.connected_by_user_id,
  connection.created_at,
  NOW()
FROM integration_connections AS connection
WHERE connection.provider = 'microsoft_graph'
  AND connection.entra_tenant_id IS NOT NULL
  AND connection.connected_by_user_id IS NOT NULL
ON CONFLICT (tenant_id) DO NOTHING;

DO $migration$
DECLARE
  app_schema NAME := current_schema();
BEGIN
  EXECUTE format(
    $definition$
      CREATE OR REPLACE FUNCTION %1$I.set_microsoft_graph_tenant_config(
        p_tenant_id UUID,
        p_provider TEXT,
        p_entra_tenant_id UUID,
        p_actor_id UUID
      )
      RETURNS UUID
      LANGUAGE plpgsql
      SECURITY DEFINER
      SET search_path = pg_catalog, %1$I
      AS $body$
      DECLARE
        existing_config RECORD;
        existing_connection RECORD;
        saved_config_id UUID;
        now_at TIMESTAMPTZ := pg_catalog.clock_timestamp();
      BEGIN
        IF p_provider <> 'microsoft_graph'
          OR p_tenant_id IS NULL
          OR p_entra_tenant_id IS NULL
          OR p_actor_id IS NULL
        THEN
          RAISE EXCEPTION 'invalid_microsoft_graph_tenant_config';
        END IF;

        PERFORM pg_catalog.pg_advisory_xact_lock(
          pg_catalog.hashtextextended(
            %2$L || ':' || p_tenant_id::TEXT || ':' || p_provider,
            0
          )
        );

        PERFORM 1
        FROM %1$I.users AS platform_user
        WHERE platform_user.tenant_id = p_tenant_id
          AND platform_user.id = p_actor_id
          AND platform_user.status = 'active'
          AND NOT platform_user.must_change_password
          AND platform_user.role IN ('transformation_office', 'tenant_admin')
        FOR UPDATE;

        IF NOT FOUND THEN
          RAISE EXCEPTION 'microsoft_graph_config_actor_not_authorized';
        END IF;

        SELECT config.*
        INTO existing_config
        FROM %1$I.microsoft_graph_tenant_configs AS config
        WHERE config.tenant_id = p_tenant_id
          AND config.provider = p_provider
        FOR UPDATE;

        SELECT connection.id, connection.entra_tenant_id
        INTO existing_connection
        FROM %1$I.integration_connections AS connection
        WHERE connection.tenant_id = p_tenant_id
          AND connection.provider = p_provider
        FOR UPDATE;

        IF FOUND
          AND existing_connection.entra_tenant_id IS DISTINCT FROM p_entra_tenant_id
        THEN
          RAISE EXCEPTION 'microsoft_graph_connection_must_be_disconnected';
        END IF;

        IF existing_config.entra_tenant_id IS DISTINCT FROM p_entra_tenant_id THEN
          UPDATE %1$I.integration_oauth_states AS oauth
          SET
            consumed_at = COALESCE(oauth.consumed_at, now_at),
            cancelled_at = now_at,
            pkce_verifier_encrypted = NULL,
            failure_code = 'tenant_directory_changed'
          WHERE oauth.tenant_id = p_tenant_id
            AND oauth.provider = p_provider
            AND oauth.cancelled_at IS NULL
            AND oauth.failed_at IS NULL
            AND oauth.completed_at IS NULL;
        END IF;

        INSERT INTO %1$I.microsoft_graph_tenant_configs AS config (
          tenant_id,
          provider,
          entra_tenant_id,
          configured_by_user_id,
          created_at,
          updated_at
        ) VALUES (
          p_tenant_id,
          p_provider,
          p_entra_tenant_id,
          p_actor_id,
          now_at,
          now_at
        )
        ON CONFLICT (tenant_id) DO UPDATE SET
          provider = EXCLUDED.provider,
          entra_tenant_id = EXCLUDED.entra_tenant_id,
          configured_by_user_id = EXCLUDED.configured_by_user_id,
          updated_at = now_at
        WHERE config.tenant_id = EXCLUDED.tenant_id
        RETURNING tenant_id INTO saved_config_id;

        IF saved_config_id IS NULL THEN
          RAISE EXCEPTION 'microsoft_graph_tenant_config_not_saved';
        END IF;

        INSERT INTO %1$I.audit_log (
          tenant_id,
          user_id,
          entity_type,
          entity_id,
          action,
          before_data,
          after_data
        ) VALUES (
          p_tenant_id,
          p_actor_id,
          'integration_configuration',
          p_tenant_id,
          CASE WHEN existing_config.tenant_id IS NULL THEN 'create' ELSE 'update' END,
          CASE
            WHEN existing_config.tenant_id IS NULL THEN NULL
            ELSE pg_catalog.jsonb_build_object(
              'provider', p_provider,
              'entra_tenant_id', existing_config.entra_tenant_id
            )
          END,
          pg_catalog.jsonb_build_object(
            'provider', p_provider,
            'entra_tenant_id', p_entra_tenant_id
          )
        );

        RETURN saved_config_id;
      END
      $body$
    $definition$,
    app_schema,
    app_schema::TEXT
  );

  EXECUTE format(
    'REVOKE ALL PRIVILEGES ON FUNCTION %I.set_microsoft_graph_tenant_config(UUID, TEXT, UUID, UUID) '
    'FROM PUBLIC, anon, authenticated, service_role',
    app_schema
  );
  EXECUTE format(
    'GRANT EXECUTE ON FUNCTION %I.set_microsoft_graph_tenant_config(UUID, TEXT, UUID, UUID) '
    'TO service_role',
    app_schema
  );
END
$migration$;

COMMIT;
