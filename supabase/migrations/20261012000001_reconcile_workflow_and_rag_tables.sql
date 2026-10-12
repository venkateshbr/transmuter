-- Reconcile three deployed development tables missing from canonical replay.
-- Issue #603, parent release review #600. DDL collected read-only from Hostinger
-- transmuter_dev on 2026-10-12. Existing deployed tables and data are preserved.
-- Unqualified names intentionally follow the selected application search_path.
-- Added authenticated SELECT access remains tenant-scoped. Existing/default
-- write ACLs are not revoked here; privilege hardening is tracked in #602.

DO $reconcile$
BEGIN
  IF to_regclass('initiative_intake_workflow_runs') IS NULL THEN
    CREATE TABLE initiative_intake_workflow_runs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    submitter_user_id uuid NOT NULL,
    raw_text text NOT NULL,
    status text DEFAULT 'extracting'::text NOT NULL,
    extracted_draft jsonb DEFAULT '{}'::jsonb NOT NULL,
    kpi_suggestions jsonb DEFAULT '[]'::jsonb NOT NULL,
    risk_suggestions jsonb DEFAULT '[]'::jsonb NOT NULL,
    created_initiative_id uuid,
    error text,
    expires_at timestamp with time zone DEFAULT (now() + '48:00:00'::interval) NOT NULL,
    approved_at timestamp with time zone,
    rejected_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT initiative_intake_workflow_runs_status_check CHECK ((status = ANY (ARRAY['extracting'::text, 'suggesting'::text, 'awaiting_review'::text, 'approved'::text, 'rejected'::text, 'expired'::text, 'failed'::text])))
    );

    ALTER TABLE ONLY initiative_intake_workflow_runs
    ADD CONSTRAINT initiative_intake_workflow_runs_pkey PRIMARY KEY (id);

    CREATE INDEX iiwf_tenant_status_idx ON initiative_intake_workflow_runs USING btree (tenant_id, status, created_at DESC);

    ALTER TABLE ONLY initiative_intake_workflow_runs
    ADD CONSTRAINT initiative_intake_workflow_runs_created_initiative_id_fkey FOREIGN KEY (created_initiative_id) REFERENCES initiatives(id) ON DELETE SET NULL;

    ALTER TABLE ONLY initiative_intake_workflow_runs
    ADD CONSTRAINT initiative_intake_workflow_runs_submitter_user_id_fkey FOREIGN KEY (submitter_user_id) REFERENCES users(id);

    ALTER TABLE ONLY initiative_intake_workflow_runs
    ADD CONSTRAINT initiative_intake_workflow_runs_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES organizations(id) ON DELETE CASCADE;

    CREATE POLICY iiwf_insert ON initiative_intake_workflow_runs FOR INSERT WITH CHECK ((tenant_id = current_tenant_id()));

    CREATE POLICY iiwf_select ON initiative_intake_workflow_runs FOR SELECT USING ((tenant_id = current_tenant_id()));

    CREATE POLICY iiwf_update ON initiative_intake_workflow_runs FOR UPDATE USING ((tenant_id = current_tenant_id())) WITH CHECK ((tenant_id = current_tenant_id()));

    ALTER TABLE initiative_intake_workflow_runs ENABLE ROW LEVEL SECURITY;
  END IF;
END
$reconcile$;

GRANT SELECT ON initiative_intake_workflow_runs TO authenticated;
GRANT ALL ON initiative_intake_workflow_runs TO service_role;

DO $reconcile$
BEGIN
  IF to_regclass('meeting_notes_workflow_runs') IS NULL THEN
    CREATE TABLE meeting_notes_workflow_runs (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    meeting_id uuid NOT NULL,
    session_id uuid NOT NULL,
    submitter_user_id uuid NOT NULL,
    transcript_text text NOT NULL,
    status text DEFAULT 'chunking'::text NOT NULL,
    chunks jsonb DEFAULT '[]'::jsonb NOT NULL,
    action_items jsonb DEFAULT '[]'::jsonb NOT NULL,
    decisions jsonb DEFAULT '[]'::jsonb NOT NULL,
    initiative_updates jsonb DEFAULT '[]'::jsonb NOT NULL,
    error text,
    expires_at timestamp with time zone DEFAULT (now() + '24:00:00'::interval) NOT NULL,
    approved_at timestamp with time zone,
    rejected_at timestamp with time zone,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT meeting_notes_workflow_runs_status_check CHECK ((status = ANY (ARRAY['chunking'::text, 'extracting'::text, 'awaiting_review'::text, 'approved'::text, 'rejected'::text, 'expired'::text, 'failed'::text])))
    );

    ALTER TABLE ONLY meeting_notes_workflow_runs
    ADD CONSTRAINT meeting_notes_workflow_runs_pkey PRIMARY KEY (id);

    CREATE INDEX mnwf_session_idx ON meeting_notes_workflow_runs USING btree (tenant_id, session_id, created_at DESC);

    CREATE INDEX mnwf_tenant_status_idx ON meeting_notes_workflow_runs USING btree (tenant_id, status, created_at DESC);

    ALTER TABLE ONLY meeting_notes_workflow_runs
    ADD CONSTRAINT meeting_notes_workflow_runs_meeting_id_fkey FOREIGN KEY (meeting_id) REFERENCES meetings(id) ON DELETE CASCADE;

    ALTER TABLE ONLY meeting_notes_workflow_runs
    ADD CONSTRAINT meeting_notes_workflow_runs_session_id_fkey FOREIGN KEY (session_id) REFERENCES meeting_sessions(id) ON DELETE CASCADE;

    ALTER TABLE ONLY meeting_notes_workflow_runs
    ADD CONSTRAINT meeting_notes_workflow_runs_submitter_user_id_fkey FOREIGN KEY (submitter_user_id) REFERENCES users(id);

    ALTER TABLE ONLY meeting_notes_workflow_runs
    ADD CONSTRAINT meeting_notes_workflow_runs_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES organizations(id) ON DELETE CASCADE;

    ALTER TABLE meeting_notes_workflow_runs ENABLE ROW LEVEL SECURITY;

    CREATE POLICY mnwf_insert ON meeting_notes_workflow_runs FOR INSERT WITH CHECK ((tenant_id = current_tenant_id()));

    CREATE POLICY mnwf_select ON meeting_notes_workflow_runs FOR SELECT USING ((tenant_id = current_tenant_id()));

    CREATE POLICY mnwf_update ON meeting_notes_workflow_runs FOR UPDATE USING ((tenant_id = current_tenant_id())) WITH CHECK ((tenant_id = current_tenant_id()));
  END IF;
END
$reconcile$;

GRANT SELECT ON meeting_notes_workflow_runs TO authenticated;
GRANT ALL ON meeting_notes_workflow_runs TO service_role;

DO $reconcile$
BEGIN
  IF to_regclass('portfolio_rag_documents') IS NULL THEN
    CREATE TABLE portfolio_rag_documents (
    id uuid DEFAULT gen_random_uuid() NOT NULL,
    tenant_id uuid NOT NULL,
    source_type text NOT NULL,
    source_id uuid NOT NULL,
    title text NOT NULL,
    content text NOT NULL,
    search_text text NOT NULL,
    metadata jsonb DEFAULT '{}'::jsonb NOT NULL,
    created_at timestamp with time zone DEFAULT now() NOT NULL,
    updated_at timestamp with time zone DEFAULT now() NOT NULL,
    CONSTRAINT portfolio_rag_documents_source_type_check CHECK ((source_type = ANY (ARRAY['initiative'::text, 'milestone'::text, 'kpi'::text, 'risk'::text])))
    );

    ALTER TABLE ONLY portfolio_rag_documents
    ADD CONSTRAINT portfolio_rag_documents_pkey PRIMARY KEY (id);

    ALTER TABLE ONLY portfolio_rag_documents
    ADD CONSTRAINT portfolio_rag_documents_tenant_id_source_type_source_id_key UNIQUE (tenant_id, source_type, source_id);

    CREATE INDEX portfolio_rag_documents_tenant_idx ON portfolio_rag_documents USING btree (tenant_id, source_type);

    ALTER TABLE ONLY portfolio_rag_documents
    ADD CONSTRAINT portfolio_rag_documents_tenant_id_fkey FOREIGN KEY (tenant_id) REFERENCES organizations(id) ON DELETE CASCADE;

    ALTER TABLE portfolio_rag_documents ENABLE ROW LEVEL SECURITY;

    CREATE POLICY portfolio_rag_documents_delete ON portfolio_rag_documents FOR DELETE USING ((tenant_id = current_tenant_id()));

    CREATE POLICY portfolio_rag_documents_insert ON portfolio_rag_documents FOR INSERT WITH CHECK ((tenant_id = current_tenant_id()));

    CREATE POLICY portfolio_rag_documents_select ON portfolio_rag_documents FOR SELECT USING ((tenant_id = current_tenant_id()));

    CREATE POLICY portfolio_rag_documents_update ON portfolio_rag_documents FOR UPDATE USING ((tenant_id = current_tenant_id())) WITH CHECK ((tenant_id = current_tenant_id()));
  END IF;
END
$reconcile$;

GRANT SELECT ON portfolio_rag_documents TO authenticated;
GRANT ALL ON portfolio_rag_documents TO service_role;
