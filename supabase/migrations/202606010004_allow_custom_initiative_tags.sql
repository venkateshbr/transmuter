-- Allow tenant-configured initiative tags.
--
-- The application reads tags from organization.settings.strategic_parameters.tags.
-- A legacy fixed-value check constraint blocked those configurable values at write time.
-- Schema-agnostic: resolves through the session search_path so the drop applies
-- to the deployment schema (transmuter / transmuter_dev), not a hardcoded one.
alter table initiatives
  drop constraint if exists initiatives_tag_check;
