-- #602: Direct SQL/PostgREST must enforce the same operating-model capabilities
-- as the API. Restrictive policies compose with existing tenant policies.
BEGIN;

CREATE FUNCTION app_owns_initiative(owner_id UUID, group_owner_id UUID)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT current_user_role() = 'initiative_owner'
   AND auth.uid() IN (owner_id, group_owner_id)
$$;
CREATE FUNCTION app_leads_workstream(workstream UUID)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT current_user_role() = 'workstream_lead' AND EXISTS (
   SELECT 1 FROM user_workstreams uw WHERE uw.tenant_id = current_tenant_id()
   AND uw.user_id = auth.uid() AND uw.workstream_id = workstream)
$$;
CREATE FUNCTION app_can_edit_initiative(owner_id UUID, group_owner_id UUID, workstream_id UUID)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT current_user_role() = 'transformation_office'
   OR app_owns_initiative(owner_id, group_owner_id) OR app_leads_workstream(workstream_id)
$$;
CREATE FUNCTION app_can_execute_initiative(target UUID)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT EXISTS (SELECT 1 FROM initiatives i WHERE i.id = target
   AND i.tenant_id = current_tenant_id() AND (
   current_user_role() IN ('transformation_office','pmo_lead')
   OR app_owns_initiative(i.owner_id,i.group_owner_id) OR app_leads_workstream(i.workstream_id)))
$$;
CREATE FUNCTION app_can_execute_milestone(target UUID)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT EXISTS (SELECT 1 FROM milestones m WHERE m.id = target
   AND m.tenant_id = current_tenant_id() AND app_can_execute_initiative(m.initiative_id))
$$;

CREATE POLICY operating_model_insert ON initiatives AS RESTRICTIVE FOR INSERT TO authenticated
 WITH CHECK (tenant_id = current_tenant_id() AND current_user_role() = 'transformation_office');
CREATE POLICY operating_model_update ON initiatives AS RESTRICTIVE FOR UPDATE TO authenticated
 USING (tenant_id = current_tenant_id() AND (current_user_role() = 'pmo_lead'
   OR app_can_edit_initiative(owner_id,group_owner_id,workstream_id)))
 WITH CHECK (tenant_id = current_tenant_id() AND (current_user_role() = 'pmo_lead'
   OR app_can_edit_initiative(owner_id,group_owner_id,workstream_id)));
CREATE POLICY operating_model_delete ON initiatives AS RESTRICTIVE FOR DELETE TO authenticated
 USING (tenant_id = current_tenant_id() AND current_user_role() = 'transformation_office');

CREATE FUNCTION guard_initiative_operating_fields() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF current_user = 'authenticated' THEN
   IF NEW.id IS DISTINCT FROM OLD.id OR NEW.tenant_id IS DISTINCT FROM OLD.tenant_id THEN
     RAISE EXCEPTION 'Initiative identity cannot be changed' USING ERRCODE = '42501';
   END IF;
   IF current_user_role() <> 'transformation_office' AND (
     NEW.owner_id IS DISTINCT FROM OLD.owner_id OR NEW.group_owner_id IS DISTINCT FROM OLD.group_owner_id
     OR NEW.workstream_id IS DISTINCT FROM OLD.workstream_id OR NEW.archived_at IS DISTINCT FROM OLD.archived_at
     OR NEW.initiative_code IS DISTINCT FROM OLD.initiative_code) THEN
     RAISE EXCEPTION 'Assignment and archive lifecycle require Transformation Office' USING ERRCODE = '42501';
   END IF;
   IF current_user_role() = 'pmo_lead' AND (
     (to_jsonb(NEW) - ARRAY['summary','lessons_learned','updated_at']) IS DISTINCT FROM
     (to_jsonb(OLD) - ARRAY['summary','lessons_learned','updated_at'])) THEN
     RAISE EXCEPTION 'PMO may update execution summaries only' USING ERRCODE = '42501';
   END IF;
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER guard_initiative_operating_fields BEFORE UPDATE ON initiatives
 FOR EACH ROW EXECUTE FUNCTION guard_initiative_operating_fields();

-- Gate submissions retain configured approval authority, including owned initiatives.
CREATE FUNCTION app_can_submit_gate(target UUID, gate INTEGER)
RETURNS BOOLEAN LANGUAGE sql STABLE AS $$
 SELECT current_user_role() = 'transformation_office' OR EXISTS (
   SELECT 1 FROM stage_gate_definitions d JOIN initiatives i ON i.id = target
   WHERE d.tenant_id = current_tenant_id() AND i.tenant_id = current_tenant_id()
   AND d.gate_number = gate AND d.is_active AND current_user_role() = ANY(d.approver_roles)
   AND (current_user_role() <> 'initiative_owner' OR app_owns_initiative(i.owner_id,i.group_owner_id)))
$$;

-- No scoped user can add themselves to a workstream to expand their authority.
DO $policies$
DECLARE item RECORD; command TEXT; expression TEXT;
BEGIN
 FOR item IN SELECT * FROM (VALUES
  ('users','app_can_manage_tenant_setup()'),
  ('user_workstreams','app_can_manage_tenant_setup()'),
  ('user_invites','app_can_manage_tenant_setup()'),
  ('business_units','app_can_manage_tenant_setup()'),
  ('workstreams','app_can_manage_tenant_setup()'),
  ('milestones','app_can_execute_initiative(initiative_id)'),
  ('milestone_checklist','app_can_execute_milestone(milestone_id)'),
  ('milestone_dependencies','app_can_execute_milestone(downstream_milestone_id)'),
  ('kpis','app_can_execute_initiative(initiative_id)'),
  ('risks','app_can_execute_initiative(initiative_id)'),
  ('status_updates','app_can_execute_initiative(initiative_id)'),
  ('initiative_team','app_can_execute_initiative(initiative_id)'),
  ('initiative_business_units','EXISTS (SELECT 1 FROM initiatives i WHERE i.id = initiative_id AND i.tenant_id = current_tenant_id() AND app_can_edit_initiative(i.owner_id,i.group_owner_id,i.workstream_id))'),
  ('financial_metric_values','app_can_manage_initiative_financials(initiative_id)'),
  ('financial_cost_lines','app_can_manage_initiative_financials(initiative_id)'),
  ('kpi_entries','EXISTS (SELECT 1 FROM kpis k WHERE k.id = kpi_id AND k.tenant_id = current_tenant_id() AND app_can_execute_initiative(k.initiative_id))'),
  ('nudge_log','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('stage_gates','app_can_manage_governance()'),
  ('gate_criteria','app_can_manage_governance()'),
  ('gate_submissions','app_can_submit_gate(initiative_id,gate_number)'),
  ('meeting_artifacts','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_external_events','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meetings','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_attendees','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_initiatives','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_workstreams','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_sessions','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_session_attendees','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('meeting_session_agenda_items','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('agenda_items','current_user_role() IN (''transformation_office'',''pmo_lead'')'),
  ('action_items','current_user_role() IN (''transformation_office'',''pmo_lead'')')
 ) AS rules(table_name, capability) LOOP
   expression := 'tenant_id = current_tenant_id() AND (' || item.capability || ')';
   FOREACH command IN ARRAY ARRAY['INSERT','UPDATE','DELETE'] LOOP
     EXECUTE format('CREATE POLICY %I ON %I AS RESTRICTIVE FOR %s TO authenticated %s',
       'operating_model_' || lower(command), item.table_name, command,
       CASE command WHEN 'INSERT' THEN 'WITH CHECK (' || expression || ')'
       WHEN 'UPDATE' THEN 'USING (' || expression || ') WITH CHECK (' || expression || ')'
       ELSE 'USING (' || expression || ')' END);
   END LOOP;
 END LOOP;
END $policies$;

-- Validate same-tenant references even where historical foreign keys are only on id.
-- A user cannot exploit tenant-local authority to attach a cross-tenant parent.
CREATE FUNCTION guard_operating_tenant_references() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE ref RECORD; reference_id UUID; parent_tenant UUID;
BEGIN
 IF current_user <> 'authenticated' THEN RETURN NEW; END IF;
 FOR ref IN SELECT * FROM (VALUES
   ('initiative_id','initiatives'),('milestone_id','milestones'),
   ('upstream_milestone_id','milestones'),('downstream_milestone_id','milestones'),
   ('owner_id','users'),('group_owner_id','users'),('user_id','users'),
   ('workstream_id','workstreams'),('business_unit_id','business_units'),
   ('kpi_id','kpis'),('meeting_id','meetings'),('session_id','meeting_sessions'),
   ('metric_definition_id','financial_metric_definitions'),
   ('scenario_id','financial_scenarios'),('benefit_line_id','financial_benefit_lines'),
   ('created_by','users'),('updated_by','users'),('created_by_id','users'),
   ('assignee_id','users'),('organizer_user_id','users'),
   ('submitted_by_id','users'),('decided_by_id','users'),('sent_by_id','users')
 ) AS refs(field,parent_table) LOOP
   reference_id := (to_jsonb(NEW)->>ref.field)::UUID;
   IF reference_id IS NOT NULL THEN
     EXECUTE format('SELECT tenant_id FROM %I WHERE id = $1',ref.parent_table)
       INTO parent_tenant USING reference_id;
     IF parent_tenant IS DISTINCT FROM NEW.tenant_id THEN
       RAISE EXCEPTION 'Invalid tenant reference: %',ref.field USING ERRCODE = '42501';
     END IF;
   END IF;
 END LOOP;
 RETURN NEW;
END $$;
DO $triggers$
DECLARE target TEXT;
BEGIN
 FOREACH target IN ARRAY ARRAY['initiatives','user_workstreams','milestones','milestone_checklist',
 'milestone_dependencies','kpis','kpi_entries','risks','status_updates','initiative_team',
 'initiative_business_units','financial_metric_values','financial_cost_lines','meetings',
 'meeting_initiatives','meeting_attendees','meeting_workstreams','meeting_sessions',
 'meeting_session_attendees','meeting_session_agenda_items','agenda_items','action_items',
 'meeting_artifacts','meeting_external_events','stage_gates','gate_criteria','gate_submissions',
 'financial_metric_definitions','financial_scenarios','financial_benefit_lines','nudge_log'] LOOP
   EXECUTE format('CREATE TRIGGER guard_operating_tenant_references BEFORE INSERT OR UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION guard_operating_tenant_references()',target);
 END LOOP;
END $triggers$;

-- API people mutations are service-role operations after capability checks. Direct
-- browser/SQL mutation of canonical role/status would bypass Auth claim updates.
REVOKE INSERT, UPDATE, DELETE ON users FROM authenticated;

-- Derived dependency pressure may need to update an upstream milestone owned
-- by someone else. Accept only its ID; calculate every score from tenant data.
CREATE FUNCTION calculate_milestone_pressure_internal(target UUID, tid UUID) RETURNS VOID
LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE ms milestones%ROWTYPE; direct_count INTEGER; indirect_count INTEGER;
 blast NUMERIC; urgency NUMERIC; cluster NUMERIC; slack NUMERIC := 0;
 checklist NUMERIC; self_score NUMERIC := 0; elapsed NUMERIC; days INTEGER;
BEGIN
 SELECT * INTO ms FROM milestones WHERE id = target AND tenant_id = tid;
 IF NOT FOUND THEN RETURN; END IF;
 SELECT count(*), least(2.5, coalesce(sum(CASE
   WHEN m.planned_end IS NULL THEN 0 WHEN m.planned_end < current_date THEN 1.0
   WHEN m.planned_end-current_date <= 7 THEN 0.85 WHEN m.planned_end-current_date <= 14 THEN 0.60
   WHEN m.planned_end-current_date <= 30 THEN 0.35 WHEN m.planned_end-current_date <= 60 THEN 0.15
   ELSE 0 END),0)) INTO direct_count, urgency
 FROM milestones m WHERE m.tenant_id = tid AND m.id IN (
   SELECT downstream_milestone_id FROM milestone_dependencies WHERE tenant_id = tid AND upstream_milestone_id = target);
 WITH RECURSIVE reachable(id) AS (
   SELECT downstream_milestone_id FROM milestone_dependencies WHERE tenant_id = tid AND upstream_milestone_id = target
   UNION
   SELECT d.downstream_milestone_id FROM milestone_dependencies d JOIN reachable r ON d.upstream_milestone_id = r.id WHERE d.tenant_id = tid
 ) SELECT greatest(count(*) - direct_count, 0) INTO indirect_count FROM reachable WHERE id <> target;
 blast := least(3.5, direct_count + indirect_count * 0.4);
 SELECT least(1.5, count(*) * 0.5) INTO cluster FROM milestones
 WHERE tenant_id = tid AND initiative_id = ms.initiative_id AND id <> target
 AND (status = 'overdue' OR (status <> 'complete' AND planned_end < current_date) OR pressure_score > 6.0);
 IF ms.status <> 'complete' AND ms.planned_end IS NOT NULL THEN
   days := ms.planned_end-current_date;
   IF days < 0 THEN slack := 1.5;
   ELSIF ms.planned_start IS NOT NULL THEN
     elapsed := 1 - days::NUMERIC / greatest(ms.planned_end-ms.planned_start,1);
     IF elapsed > 0 THEN slack := least(1.5, elapsed * sqrt(elapsed) * 1.5); END IF;
   ELSE slack := CASE WHEN days <= 0 THEN 1.5 WHEN days <= 7 THEN 1.2 WHEN days <= 14 THEN 0.8
     WHEN days <= 30 THEN 0.4 WHEN days <= 60 THEN 0.15 ELSE 0 END; END IF;
 END IF;
 SELECT CASE WHEN count(*)=0 THEN 0 ELSE count(*) FILTER (WHERE NOT completed)::NUMERIC/count(*)*0.5 END
 INTO checklist FROM milestone_checklist WHERE tenant_id = tid AND milestone_id = target;
 self_score := CASE WHEN ms.status='overdue' THEN 0.5 WHEN ms.status='in_progress' THEN 0.2
 WHEN ms.status='not_started' AND ms.planned_start < current_date
 THEN least(0.5, greatest(0.1, 0.1+(current_date-ms.planned_start)*0.02))
 WHEN ms.status='not_started' THEN 0.1 ELSE 0 END;
 UPDATE milestones SET pressure_score=round(least(10, greatest(0,blast+urgency+cluster+slack+checklist+self_score)),1),
 pressure_blast_radius=round(blast,2), pressure_dep_urgency=round(urgency,2), pressure_cluster=round(cluster,2),
 pressure_slack=round(slack,2), pressure_checklist=round(checklist,2), pressure_self_status=round(self_score,2)
 WHERE id=target AND tenant_id=tid;
END $$;

-- Only this wrapper is callable by a browser JWT. The internal calculator
-- accepts trusted trigger inputs and is never exposed as a public RPC.
CREATE FUNCTION recalculate_milestone_pressure(target UUID) RETURNS VOID
LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE tid UUID := current_tenant_id();
BEGIN
 IF tid IS NULL OR NOT (app_can_execute_milestone(target) OR EXISTS (
   SELECT 1 FROM milestone_dependencies d WHERE d.tenant_id = tid
   AND d.upstream_milestone_id = target AND app_can_execute_milestone(d.downstream_milestone_id)
 )) THEN RAISE EXCEPTION 'Milestone pressure recalculation is not authorized' USING ERRCODE = '42501'; END IF;
 PERFORM calculate_milestone_pressure_internal(target, tid);
END $$;

-- DELETE authorization comes from OLD's downstream milestone. Recalculate
-- inside the same transaction; removing the edge cannot lose that authority.
CREATE FUNCTION refresh_deleted_dependency_pressure() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER AS $$
DECLARE tid UUID := current_tenant_id();
BEGIN
 IF tid IS NULL THEN RETURN OLD; END IF;
 IF OLD.tenant_id IS DISTINCT FROM tid OR (
   EXISTS (SELECT 1 FROM milestones WHERE id = OLD.downstream_milestone_id AND tenant_id = tid)
   AND NOT app_can_execute_milestone(OLD.downstream_milestone_id)) THEN
   RAISE EXCEPTION 'Dependency deletion is not authorized' USING ERRCODE = '42501';
 END IF;
 PERFORM calculate_milestone_pressure_internal(OLD.upstream_milestone_id, tid);
 PERFORM calculate_milestone_pressure_internal(OLD.downstream_milestone_id, tid);
 RETURN OLD;
END $$;
CREATE TRIGGER refresh_deleted_dependency_pressure AFTER DELETE ON milestone_dependencies
 FOR EACH ROW EXECUTE FUNCTION refresh_deleted_dependency_pressure();

CREATE FUNCTION guard_milestone_derived_pressure() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF current_user='authenticated' AND (
   NEW.pressure_score IS DISTINCT FROM OLD.pressure_score
   OR NEW.pressure_blast_radius IS DISTINCT FROM OLD.pressure_blast_radius
   OR NEW.pressure_dep_urgency IS DISTINCT FROM OLD.pressure_dep_urgency
   OR NEW.pressure_cluster IS DISTINCT FROM OLD.pressure_cluster
   OR NEW.pressure_slack IS DISTINCT FROM OLD.pressure_slack
   OR NEW.pressure_checklist IS DISTINCT FROM OLD.pressure_checklist
   OR NEW.pressure_self_status IS DISTINCT FROM OLD.pressure_self_status
 ) THEN RAISE EXCEPTION 'Pressure must be derived from milestone data' USING ERRCODE='42501'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER guard_milestone_derived_pressure BEFORE INSERT OR UPDATE ON milestones
 FOR EACH ROW EXECUTE FUNCTION guard_milestone_derived_pressure();

-- Bind every new helper to its application schema (works in public/dev/prod).
DO $paths$
DECLARE fn RECORD;
BEGIN
 FOR fn IN SELECT p.oid::regprocedure AS signature FROM pg_proc p
 JOIN pg_namespace n ON n.oid=p.pronamespace WHERE n.nspname=current_schema()
 AND p.proname IN ('app_owns_initiative','app_leads_workstream','app_can_edit_initiative',
 'app_can_execute_initiative','app_can_execute_milestone','guard_initiative_operating_fields',
 'guard_operating_tenant_references','recalculate_milestone_pressure','guard_milestone_derived_pressure',
 'calculate_milestone_pressure_internal','refresh_deleted_dependency_pressure','app_can_submit_gate',
 'current_tenant_id','current_user_role') LOOP
   EXECUTE format('ALTER FUNCTION %s SET search_path = pg_catalog, %I, pg_temp',fn.signature,current_schema());
   EXECUTE format('REVOKE ALL ON FUNCTION %s FROM PUBLIC, anon',fn.signature);
   IF fn.signature::TEXT LIKE '%calculate_milestone_pressure_internal(%'
      OR fn.signature::TEXT LIKE '%refresh_deleted_dependency_pressure(%' THEN
     EXECUTE format('REVOKE ALL ON FUNCTION %s FROM authenticated, service_role',fn.signature);
   ELSE
     EXECUTE format('GRANT EXECUTE ON FUNCTION %s TO authenticated, service_role',fn.signature);
   END IF;
 END LOOP;
END $paths$;
-- These are system-authored events and internal agent state. Ordinary users
-- may read tenant-scoped evidence but cannot fabricate it through PostgREST.
REVOKE INSERT, UPDATE, DELETE ON audit_log, agent_audit_log, agent_corrections,
 agent_metrics, initiative_intake_workflow_runs, meeting_notes_workflow_runs,
 portfolio_rag_documents, shared_cost_allocation_audit_events
 FROM PUBLIC, anon, authenticated;

-- Match the API audit-log read capability without changing directory lookups.
CREATE POLICY operating_model_select ON audit_log AS RESTRICTIVE FOR SELECT TO authenticated
 USING (tenant_id = current_tenant_id()
   AND current_user_role() IN ('transformation_office','tenant_admin'));

-- These privileges bypass RLS or create schema-level attack surfaces.
DO $ordinary_acl$
BEGIN
 EXECUTE format('REVOKE TRUNCATE, REFERENCES, TRIGGER ON ALL TABLES IN SCHEMA %I FROM PUBLIC, anon, authenticated', current_schema());
END $ordinary_acl$;
COMMIT;
