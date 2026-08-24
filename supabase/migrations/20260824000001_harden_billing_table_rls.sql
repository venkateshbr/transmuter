-- Harden billing-table RLS: subscription plans, signup intents, and tenant
-- subscriptions are written exclusively by the service-role billing pipeline
-- (Stripe checkout/webhook provisioning). The original core-schema policies
-- allowed any authenticated tenant member to INSERT/UPDATE these rows with only
-- a tenant_id predicate and no role gate. Remove the write policies and revoke
-- write privileges from anon/authenticated, matching the treatment already
-- applied to users/user_invites. SELECT stays tenant-scoped for billing views.
--
-- Also rewrite the initiative_team policies to use the hardened
-- current_tenant_id() helper (signed app_metadata claim verification) instead
-- of a raw users-table subquery — the only table still using the legacy
-- pattern after 20260711000001.

-- 1. Billing tables: drop write policies.
DROP POLICY IF EXISTS "sub_plans_insert" ON subscription_plans;
DROP POLICY IF EXISTS "sub_plans_update" ON subscription_plans;
DROP POLICY IF EXISTS "signup_intents_insert" ON signup_intents;
DROP POLICY IF EXISTS "signup_intents_update" ON signup_intents;
DROP POLICY IF EXISTS "tenant_subs_insert" ON tenant_subscriptions;
DROP POLICY IF EXISTS "tenant_subs_update" ON tenant_subscriptions;

-- 2. Belt and braces: revoke write privileges from client roles entirely.
REVOKE INSERT, UPDATE, DELETE ON subscription_plans FROM PUBLIC, anon, authenticated;
REVOKE INSERT, UPDATE, DELETE ON signup_intents FROM PUBLIC, anon, authenticated;
REVOKE INSERT, UPDATE, DELETE ON tenant_subscriptions FROM PUBLIC, anon, authenticated;

-- 3. initiative_team: replace legacy users-subquery policies with the
--    hardened helper.
DROP POLICY IF EXISTS "it_select" ON initiative_team;
DROP POLICY IF EXISTS "it_insert" ON initiative_team;
DROP POLICY IF EXISTS "it_update" ON initiative_team;
DROP POLICY IF EXISTS "it_delete" ON initiative_team;

CREATE POLICY "initiative_team_select" ON initiative_team
  FOR SELECT USING (tenant_id = current_tenant_id());
CREATE POLICY "initiative_team_insert" ON initiative_team
  FOR INSERT WITH CHECK (tenant_id = current_tenant_id());
CREATE POLICY "initiative_team_update" ON initiative_team
  FOR UPDATE USING (tenant_id = current_tenant_id())
  WITH CHECK (tenant_id = current_tenant_id());
CREATE POLICY "initiative_team_delete" ON initiative_team
  FOR DELETE USING (tenant_id = current_tenant_id());
