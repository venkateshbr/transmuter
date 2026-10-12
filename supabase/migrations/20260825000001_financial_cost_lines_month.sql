-- Monthly grain for cost lines.
-- The API (cost-line models, grid/import service, dashboard summary) reads and writes
-- financial_cost_lines.month, but no earlier migration created it; it existed only on
-- hand-patched environments. NULL keeps existing quarterly rows valid.
ALTER TABLE financial_cost_lines
  ADD COLUMN IF NOT EXISTS month SMALLINT;

DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint
    WHERE conrelid = 'financial_cost_lines'::regclass
      AND conname = 'financial_cost_lines_month_check'
  ) THEN
    ALTER TABLE financial_cost_lines
      ADD CONSTRAINT financial_cost_lines_month_check
      CHECK (month IS NULL OR month BETWEEN 1 AND 12);
  END IF;
END
$$;
