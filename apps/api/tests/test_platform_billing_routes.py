from __future__ import annotations

import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from urllib.parse import parse_qs
from uuid import UUID

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.core.auth import CurrentUser, get_current_user
from app.core.config import settings
from app.core.database import get_supabase_admin
from app.main import app
from app.routers.auth import PLATFORM_TENANT_ID, _mint_token
from app.routers.platform import DeleteTenantRequest, delete_tenant
from app.services.billing import (
    select_billing_plan,
    update_platform_stripe_price_configuration,
)

client = TestClient(app)


def _platform_headers() -> dict[str, str]:
    return {
        "Authorization": (
            "Bearer "
            + _mint_token(str(PLATFORM_TENANT_ID), str(PLATFORM_TENANT_ID), "platform_admin")
        )
    }


def test_platform_admin_can_list_and_read_published_user_guides() -> None:
    listing = client.get("/platform/guides", headers=_platform_headers())

    assert listing.status_code == 200
    items = listing.json()["items"]
    assert len(items) == 4
    assert items[0]["slug"] == "administration"
    assert any(item["slug"] == "user-operations" for item in items)
    assert any(item["slug"] == "dashboards-reporting" for item in items)
    assert any(item["slug"] == "platform-design" for item in items)

    detail = client.get("/platform/guides/administration", headers=_platform_headers())

    assert detail.status_code == 200
    guide = detail.json()
    assert guide["title"] == "Transmuter Administration Guide"
    assert "<table>" in guide["html"]
    assert "Microsoft 365" in guide["html"]

    design = client.get("/platform/guides/platform-design", headers=_platform_headers())
    assert design.status_code == 200
    assert design.json()["category"] == "Design"


def test_platform_guide_routes_reject_unknown_guides_and_tenant_roles() -> None:
    missing = client.get("/platform/guides/not-a-guide", headers=_platform_headers())
    assert missing.status_code == 404

    async def tenant_user() -> CurrentUser:
        return CurrentUser(
            id=UUID("11111111-1111-1111-1111-111111111111"),
            tenant_id=UUID("22222222-2222-2222-2222-222222222222"),
            role="transformation_office",
        )

    app.dependency_overrides[get_current_user] = tenant_user
    try:
        response = client.get("/platform/guides")
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert response.status_code == 403


def test_tenant_users_cannot_use_removed_general_guide_routes() -> None:
    async def tenant_user() -> CurrentUser:
        return CurrentUser(
            id=UUID("11111111-1111-1111-1111-111111111111"),
            tenant_id=UUID("22222222-2222-2222-2222-222222222222"),
            role="viewer",
        )

    app.dependency_overrides[get_current_user] = tenant_user
    try:
        listing = client.get("/guides")
        detail = client.get("/guides/dashboards-reporting")
    finally:
        app.dependency_overrides.pop(get_current_user, None)

    assert listing.status_code == 404
    assert detail.status_code == 404


def test_platform_overview_and_delete_preview_use_real_supabase() -> None:
    overview = client.get("/platform/overview", headers=_platform_headers())

    assert overview.status_code == 200
    data = overview.json()
    assert data["summary"]["tenant_count"] >= 1
    assert data["summary"]["required_price_count"] >= 1
    assert data["tenants"]

    tenant_id = UUID(data["tenants"][0]["tenant_id"])
    preview = client.get(
        f"/platform/tenants/{tenant_id}/delete-preview",
        headers=_platform_headers(),
    )

    assert preview.status_code == 200
    preview_data = preview.json()
    assert preview_data["tenant_id"] == str(tenant_id)
    assert "users" in preview_data["object_counts"]
    assert "initiatives" in preview_data["object_counts"]
    assert "portfolio_rag_documents" in preview_data["table_counts"]


def test_platform_tenant_delete_preview_includes_portfolio_rag_documents() -> None:
    overview = client.get("/platform/overview", headers=_platform_headers())
    overview.raise_for_status()
    tenant = overview.json()["tenants"][0]

    preview = client.get(
        f"/platform/tenants/{tenant['tenant_id']}/delete-preview",
        headers=_platform_headers(),
    )

    assert preview.status_code == 200
    assert "portfolio_rag_documents" in preview.json()["table_counts"]


def test_platform_delete_preview_returns_404_for_missing_real_tenant() -> None:
    missing = UUID("ffffffff-ffff-ffff-ffff-ffffffffffff")

    response = client.get(
        f"/platform/tenants/{missing}/delete-preview",
        headers=_platform_headers(),
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Tenant not found"


def test_platform_tenant_delete_rejects_platform_pseudo_tenant() -> None:
    response = client.request(
        "DELETE",
        f"/platform/tenants/{PLATFORM_TENANT_ID}",
        headers=_platform_headers(),
        json={"confirm_slug": "platform"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Platform pseudo-tenant cannot be deleted"


def test_platform_tenant_delete_rejects_wrong_confirmation_slug() -> None:
    overview = client.get("/platform/overview", headers=_platform_headers())
    overview.raise_for_status()
    tenant = overview.json()["tenants"][0]

    response = client.request(
        "DELETE",
        f"/platform/tenants/{tenant['tenant_id']}",
        headers=_platform_headers(),
        json={"confirm_slug": f"not-{tenant['slug']}"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Confirmation slug does not match tenant slug"


async def test_platform_tenant_delete_uses_atomic_database_boundary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tenant_id = UUID("b7a91745-5542-4aeb-8125-474e221b8f37")
    fake_admin = _FakePlatformAdmin(
        tenant_id=str(tenant_id),
        slug="pilot-blank-da4f4031",
        counts={
            "financial_config_items": 20,
            "financial_config_groups": 10,
        },
    )
    monkeypatch.setattr("app.routers.platform.get_supabase_admin", lambda: fake_admin)

    data = await delete_tenant(
        tenant_id,
        DeleteTenantRequest(confirm_slug="pilot-blank-da4f4031"),
        CurrentUser(
            id=PLATFORM_TENANT_ID,
            tenant_id=PLATFORM_TENANT_ID,
            role="platform_admin",
        ),
    )

    assert data["deleted_rows"]["financial_config_items"] == 20
    assert data["deleted_rows"]["financial_config_groups"] == 10
    assert data["object_counts"]["financials"] == 30
    assert fake_admin.rpc_calls == ["platform_delete_tenant_data"]
    assert fake_admin.org is None


async def test_platform_tenant_delete_includes_metric_dependencies_and_newer_tenant_tables(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tenant_id = UUID("b7a91745-5542-4aeb-8125-474e221b8f37")
    fake_admin = _FakePlatformAdmin(
        tenant_id=str(tenant_id),
        slug="pilot-bankable-fk",
        counts={
            "financial_metric_formula_dependencies": 2,
            "financial_metric_definitions": 3,
            "financial_benefit_line_validation_events": 4,
            "integration_connections": 1,
            "shared_cost_allocation_audit_events": 5,
        },
    )
    monkeypatch.setattr("app.routers.platform.get_supabase_admin", lambda: fake_admin)

    data = await delete_tenant(
        tenant_id,
        DeleteTenantRequest(confirm_slug="pilot-bankable-fk"),
        CurrentUser(
            id=PLATFORM_TENANT_ID,
            tenant_id=PLATFORM_TENANT_ID,
            role="platform_admin",
        ),
    )

    assert data["deleted_rows"]["financial_metric_formula_dependencies"] == 2
    assert data["deleted_rows"]["financial_metric_definitions"] == 3
    assert data["object_counts"]["financials"] == 14
    assert data["object_counts"]["integrations"] == 1
    assert data["cleanup_status"] == "complete"
    assert fake_admin.rpc_calls == ["platform_delete_tenant_data"]


def test_billing_config_and_checkout_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    config = client.get("/billing/config")

    assert config.status_code == 200
    assert config.json()["provider"] in {"stripe", settings.payment_provider}

    monkeypatch.setattr(settings, "payment_provider", "disabled")
    disabled = client.post(
        "/billing/checkout-session",
        json=_checkout_payload(),
    )
    assert disabled.status_code == 400

    monkeypatch.setattr(settings, "payment_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "")
    not_configured = client.post(
        "/billing/checkout-session",
        json=_checkout_payload(),
    )
    assert not_configured.status_code == 503


def test_billing_webhook_signature_guards(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "stripe_webhook_secret", "")

    missing_secret = client.post("/billing/webhook", content=b"{}")
    assert missing_secret.status_code == 503

    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_test_secret")
    missing_signature = client.post("/billing/webhook", content=b"{}")
    assert missing_signature.status_code == 400
    assert missing_signature.json()["detail"] == "Missing Stripe signature"

    invalid_signature = client.post(
        "/billing/webhook",
        content=b"{}",
        headers={"Stripe-Signature": "t=not-a-timestamp,v1=bad"},
    )
    assert invalid_signature.status_code == 400
    assert invalid_signature.json()["detail"] == "Invalid timestamp"

    stale_payload = b'{"type":"ignored.event","data":{"object":{}}}'
    stale_header = _stripe_signature_header(stale_payload, timestamp=int(time.time()) - 600)
    stale = client.post(
        "/billing/webhook",
        content=stale_payload,
        headers={"Stripe-Signature": stale_header},
    )
    assert stale.status_code == 400
    assert stale.json()["detail"] == "Stale Stripe signature"


def test_billing_webhook_accepts_signed_ignored_event(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "stripe_webhook_secret", "whsec_test_secret")
    payload = json.dumps({"type": "invoice.payment_succeeded", "data": {"object": {}}}).encode()

    response = client.post(
        "/billing/webhook",
        content=payload,
        headers={"Stripe-Signature": _stripe_signature_header(payload)},
    )

    assert response.status_code == 200
    assert response.json() == {
        "received": True,
        "event_type": "invoice.payment_succeeded",
        "provisioning_status": "ignored",
        "tenant_id": None,
        "organization_slug": None,
        "initial_admin_user_id": None,
    }


def test_billing_config_exposes_slug_validation_metadata() -> None:
    config = client.get("/billing/config")

    assert config.status_code == 200
    data = config.json()
    assert data["organization_slug_pattern"] == r"^[a-z0-9-]+$"
    assert data["organization_slug_min_length"] == 2
    assert data["organization_slug_max_length"] == 80


def test_checkout_session_resolves_redirect_urls_from_request_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "payment_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")

    fake_service = _FakeBillingProvisioningService()
    fake_stripe = _FakeStripeAsyncClient(
        response_payload={"id": "cs_test_123", "url": "https://stripe.example/session"}
    )
    monkeypatch.setattr(
        "app.routers.billing.BillingProvisioningService", lambda client: fake_service
    )
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    response = client.post(
        "/billing/checkout-session",
        headers={"Origin": "https://demo.transmuter.test"},
        json={
            **_checkout_payload(),
            "success_url": "/billing/checkout/success?source=demo",
            "cancel_url": "https://example.com/cancel",
        },
    )

    assert response.status_code == 200
    assert response.json() == {
        "checkout_url": "https://stripe.example/session",
        "session_id": "cs_test_123",
    }
    assert fake_stripe.last_request is not None
    sent = parse_qs(str(fake_stripe.last_request["content"]))
    assert sent["success_url"] == [
        "https://demo.transmuter.test/billing/checkout/success?source=demo"
    ]
    assert sent["cancel_url"] == ["https://example.com/cancel"]


def test_checkout_session_uses_price_data_for_placeholder_price_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "payment_provider", "stripe")
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")
    monkeypatch.setattr(settings, "stripe_price_team_monthly", "replace-with-price-id")

    fake_stripe = _FakeStripeAsyncClient(
        response_payload={"id": "cs_test_123", "url": "https://stripe.example/session"}
    )
    fake_service = _FakeBillingProvisioningService()
    fake_service.stripe_price_id = ""
    monkeypatch.setattr(
        "app.routers.billing.BillingProvisioningService", lambda client: fake_service
    )
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    response = client.post(
        "/billing/checkout-session",
        headers={"Origin": "https://demo.transmuter.test"},
        json={
            **_checkout_payload(),
            "organization_slug": "placeholder-price-org",
            "admin_email": "placeholder-price@example.com",
        },
    )

    assert response.status_code == 200
    assert fake_stripe.last_request is not None
    sent = parse_qs(str(fake_stripe.last_request["content"]))
    assert "line_items[0][price]" not in sent
    assert sent["line_items[0][price_data][currency]"] == ["usd"]
    assert sent["line_items[0][price_data][unit_amount]"] == ["99900"]
    assert sent["line_items[0][price_data][recurring][interval]"] == ["month"]
    assert sent["line_items[0][price_data][product_data][name]"] == ["Transmuter Team"]


def test_select_billing_plan_prefers_platform_stripe_price_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "stripe_price_team_monthly", "price_env_team_month")
    fake_admin = _FakePriceConfigAdmin(
        rows=[
            {
                "tenant_id": str(PLATFORM_TENANT_ID),
                "plan_code": "team",
                "plan_name": "Transmuter Team",
                "billing_interval": "month",
                "amount_cents": 99900,
                "currency": "usd",
                "stripe_price_id": "price_platform_team_month",
                "is_active": True,
            }
        ]
    )

    plan = select_billing_plan(25, "month", fake_admin)

    assert plan.code == "team"
    assert plan.stripe_price_id == "price_platform_team_month"


def test_select_billing_plan_uses_env_fallback_when_platform_price_is_null(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "stripe_price_team_monthly", "price_env_team_month")
    fake_admin = _FakePriceConfigAdmin(
        rows=[
            {
                "tenant_id": str(PLATFORM_TENANT_ID),
                "plan_code": "team",
                "plan_name": "Transmuter Team",
                "billing_interval": "month",
                "amount_cents": 99900,
                "currency": "usd",
                "stripe_price_id": None,
                "is_active": True,
            }
        ]
    )

    plan = select_billing_plan(25, "month", fake_admin)

    assert plan.stripe_price_id == "price_env_team_month"


def test_platform_stripe_price_update_persists_platform_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    fake_admin = _FakePriceConfigAdmin(rows=[])
    monkeypatch.setattr("app.routers.platform.get_supabase_admin", lambda: fake_admin)

    response = client.put(
        "/platform/billing/stripe-prices",
        headers=_platform_headers(),
        json={
            "items": [
                {
                    "plan_code": "team",
                    "billing_interval": "month",
                    "stripe_price_id": "price_platform_team_month",
                }
            ]
        },
    )

    assert response.status_code == 200
    data = response.json()
    team_month = next(
        price
        for price in data["items"]
        if price["plan_code"] == "team" and price["billing_interval"] == "month"
    )
    assert team_month["price_id"] == "price_platform_team_month"
    assert team_month["source"] == "platform"
    assert fake_admin.upsert_payloads[0]["stripe_price_id"] == "price_platform_team_month"


def test_platform_stripe_price_update_rejects_secret_keys() -> None:
    fake_admin = _FakePriceConfigAdmin(rows=[])

    with pytest.raises(HTTPException) as exc:
        update_platform_stripe_price_configuration(
            fake_admin,
            [
                {
                    "plan_code": "team",
                    "billing_interval": "month",
                    "stripe_price_id": "sk_test_secret",
                }
            ],
            updated_by=str(PLATFORM_TENANT_ID),
        )

    assert exc.value.status_code == 422
    assert fake_admin.upsert_payloads == []


def test_checkout_completion_provisions_paid_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")

    fake_service = _FakeBillingProvisioningService()
    fake_stripe = _FakeStripeAsyncClient(
        response_payload={
            "id": "cs_test_123",
            "status": "complete",
            "payment_status": "paid",
            "customer": "cus_test_123",
            "subscription": "sub_test_123",
            "metadata": {"signup_intent_id": "intent_test_123"},
        }
    )
    monkeypatch.setattr(
        "app.routers.billing.BillingProvisioningService", lambda client: fake_service
    )
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    response = client.post(
        "/billing/checkout-completion",
        json={"session_id": "cs_test_123"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "received": True,
        "checkout_status": "complete",
        "payment_status": "paid",
        "provisioning_status": "provisioned",
        "login_ready": True,
        "tenant_id": "tenant_test_123",
        "organization_slug": "checkout-completion-org",
        "initial_admin_user_id": "user_test_123",
    }
    assert fake_stripe.last_request is not None
    assert fake_stripe.last_request["url"].endswith("/cs_test_123")
    assert fake_service.provisioned_session is not None
    assert fake_service.provisioned_session["id"] == "cs_test_123"


def test_checkout_completion_waits_for_unpaid_session(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")

    fake_service = _FakeBillingProvisioningService()
    fake_stripe = _FakeStripeAsyncClient(
        response_payload={
            "id": "cs_test_123",
            "status": "open",
            "payment_status": "unpaid",
            "metadata": {"signup_intent_id": "intent_test_123"},
        }
    )
    monkeypatch.setattr(
        "app.routers.billing.BillingProvisioningService", lambda client: fake_service
    )
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    response = client.post(
        "/billing/checkout-completion",
        json={"session_id": "cs_test_123"},
    )

    assert response.status_code == 200
    assert response.json()["provisioning_status"] == "pending_payment"
    assert response.json()["login_ready"] is False
    assert fake_service.provisioned_session is None


def test_checkout_completion_surfaces_hard_provisioning_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")

    fake_service = _FakeBillingProvisioningService()
    fake_service.provisioning_error = HTTPException(
        status_code=409,
        detail="Initial admin email already belongs to an existing workspace",
    )
    fake_stripe = _FakeStripeAsyncClient(
        response_payload={
            "id": "cs_test_123",
            "status": "complete",
            "payment_status": "paid",
            "customer": "cus_test_123",
            "subscription": "sub_test_123",
            "metadata": {"signup_intent_id": "intent_test_123"},
        }
    )
    monkeypatch.setattr(
        "app.routers.billing.BillingProvisioningService", lambda client: fake_service
    )
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    response = client.post(
        "/billing/checkout-completion",
        json={"session_id": "cs_test_123"},
    )

    assert response.status_code == 200
    assert response.json() == {
        "received": True,
        "checkout_status": "complete",
        "payment_status": "paid",
        "provisioning_status": "failed",
        "error_detail": "Initial admin email already belongs to an existing workspace",
        "login_ready": False,
    }
    assert fake_service.failed_checkout == {
        "signup_intent_id": "intent_test_123",
        "detail": "Initial admin email already belongs to an existing workspace",
    }


def test_billing_portal_session_resolves_return_url_from_request_origin(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "stripe_secret_key", "sk_test_123")
    monkeypatch.setitem(
        app.dependency_overrides,
        get_current_user,
        lambda: CurrentUser(
            id=UUID("11111111-1111-1111-1111-111111111111"),
            tenant_id=UUID("22222222-2222-2222-2222-222222222222"),
            role="transformation_office",
            status="active",
            must_change_password=False,
        ),
    )

    fake_admin = _FakeSupabaseAdmin(
        org_data={"settings": {"billing": {"customer_id": "cus_test_123"}}},
        subscription_data={"stripe_customer_id": "cus_test_123"},
    )
    fake_stripe = _FakeStripeAsyncClient(
        response_payload={"id": "bps_test_123", "url": "https://stripe.example/portal"}
    )
    monkeypatch.setattr("app.routers.billing.get_supabase_admin", lambda: fake_admin)
    monkeypatch.setattr("app.routers.billing.httpx.AsyncClient", lambda timeout: fake_stripe)

    try:
        response = client.post(
            "/billing/portal-session",
            headers={"Origin": "https://demo.transmuter.test"},
            json={"return_url": "/billing/manage?tab=portal"},
        )

        assert response.status_code == 200
        assert response.json() == {"portal_url": "https://stripe.example/portal"}
        assert fake_stripe.last_request is not None
        sent = parse_qs(str(fake_stripe.last_request["content"]))
        assert sent["return_url"] == ["https://demo.transmuter.test/billing/manage?tab=portal"]
    finally:
        app.dependency_overrides.clear()


class _FakeBillingProvisioningService:
    def __init__(self) -> None:
        self.provisioned_session: dict[str, object] | None = None
        self.provisioning_error: HTTPException | None = None
        self.failed_checkout: dict[str, object] | None = None
        self.stripe_price_id = "price_test_123"

    def create_signup_intent(self, **kwargs: object) -> dict[str, object]:
        plan = SimpleNamespace(
            code="team",
            name="Transmuter Team",
            billing_interval=kwargs["billing_interval"],
            currency="usd",
            amount_cents=99900,
            stripe_price_id=self.stripe_price_id,
        )
        intent = {"id": "intent_test_123", "tenant_id": "tenant_test_123"}
        return {"intent": intent, "plan": plan}

    def mark_checkout_created(self, **kwargs: object) -> None:
        self.last_mark_checkout_created = kwargs  # type: ignore[attr-defined]

    def mark_checkout_failed(self, signup_intent_id: str, detail: str) -> None:
        self.failed_checkout = {
            "signup_intent_id": signup_intent_id,
            "detail": detail,
        }

    def provision_checkout_session(self, session: dict[str, object]) -> dict[str, object]:
        if self.provisioning_error:
            raise self.provisioning_error
        self.provisioned_session = session
        return {
            "provisioning_status": "provisioned",
            "tenant_id": "tenant_test_123",
            "organization_slug": "checkout-completion-org",
            "initial_admin_user_id": "user_test_123",
        }


class _FakeStripeAsyncClient:
    def __init__(self, response_payload: dict[str, object]) -> None:
        self.response_payload = response_payload
        self.last_request: dict[str, object] | None = None

    async def __aenter__(self) -> _FakeStripeAsyncClient:
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        return None

    async def post(self, url: str, content: str, headers: dict[str, str]) -> object:
        self.last_request = {"url": url, "content": content, "headers": headers}
        return SimpleNamespace(status_code=200, json=lambda: self.response_payload)

    async def get(self, url: str, headers: dict[str, str]) -> object:
        self.last_request = {"url": url, "headers": headers}
        return SimpleNamespace(status_code=200, json=lambda: self.response_payload)


class _FakePriceConfigAdmin:
    def __init__(
        self,
        *,
        rows: list[dict[str, object]],
        missing_table: bool = False,
    ) -> None:
        self.rows = rows
        self.missing_table = missing_table
        self.upsert_payloads: list[dict[str, object]] = []

    def table(self, name: str) -> _FakePriceConfigQuery:
        assert name == "platform_billing_price_config"
        return _FakePriceConfigQuery(self)


class _FakePriceConfigQuery:
    def __init__(self, admin: _FakePriceConfigAdmin) -> None:
        self._admin = admin
        self._operation = "select"
        self._payloads: list[dict[str, object]] = []

    def select(self, *args: object, **kwargs: object) -> _FakePriceConfigQuery:
        self._operation = "select"
        return self

    def eq(self, *args: object, **kwargs: object) -> _FakePriceConfigQuery:
        return self

    def order(self, *args: object, **kwargs: object) -> _FakePriceConfigQuery:
        return self

    def upsert(
        self,
        payloads: list[dict[str, object]],
        *args: object,
        **kwargs: object,
    ) -> _FakePriceConfigQuery:
        self._operation = "upsert"
        self._payloads = payloads
        return self

    def execute(self) -> SimpleNamespace:
        if self._admin.missing_table:
            raise Exception(
                "Could not find the table platform_billing_price_config in the schema cache"
            )
        if self._operation == "upsert":
            for payload in self._payloads:
                self._admin.upsert_payloads.append(payload)
                key = (
                    payload["tenant_id"],
                    payload["plan_code"],
                    payload["billing_interval"],
                )
                existing = next(
                    (
                        row
                        for row in self._admin.rows
                        if (
                            row.get("tenant_id"),
                            row.get("plan_code"),
                            row.get("billing_interval"),
                        )
                        == key
                    ),
                    None,
                )
                if existing:
                    existing.update(payload)
                else:
                    self._admin.rows.append(dict(payload))
            return SimpleNamespace(data=self._payloads)
        return SimpleNamespace(data=self._admin.rows)


class _FakeSupabaseQuery:
    def __init__(self, data: dict[str, object]) -> None:
        self._data = data

    def select(self, *args: object, **kwargs: object) -> _FakeSupabaseQuery:
        return self

    def eq(self, *args: object, **kwargs: object) -> _FakeSupabaseQuery:
        return self

    def maybe_single(self) -> _FakeSupabaseQuery:
        return self

    def execute(self) -> SimpleNamespace:
        return SimpleNamespace(data=self._data)


class _FakeSupabaseAdmin:
    def __init__(
        self, *, org_data: dict[str, object], subscription_data: dict[str, object]
    ) -> None:
        self.org_data = org_data
        self.subscription_data = subscription_data

    def table(self, name: str) -> _FakeSupabaseQuery:
        if name == "organizations":
            return _FakeSupabaseQuery(self.org_data)
        if name == "tenant_subscriptions":
            return _FakeSupabaseQuery(self.subscription_data)
        return _FakeSupabaseQuery({})


class _FakePlatformAdmin:
    def __init__(self, *, tenant_id: str, slug: str, counts: dict[str, int]) -> None:
        self.org: dict[str, object] | None = {
            "id": tenant_id,
            "name": "Pilot Blank QA",
            "slug": slug,
        }
        self.counts = counts
        self.rpc_calls: list[str] = []
        self.auth_user_ids: list[str] = []
        self.deleted_tables: list[str] = []
        self.auth = SimpleNamespace(
            admin=SimpleNamespace(delete_user=self.auth_user_ids.append),
        )

    def table(self, name: str) -> _FakePlatformQuery:
        return _FakePlatformQuery(self, name)

    def rpc(self, name: str, params: dict[str, str]) -> _FakePlatformRpc:
        self.rpc_calls.append(name)
        return _FakePlatformRpc(self, name, params)


class _FakePlatformRpc:
    def __init__(
        self,
        admin: _FakePlatformAdmin,
        name: str,
        params: dict[str, str],
    ) -> None:
        self._admin = admin
        self._name = name
        self._params = params

    def execute(self) -> SimpleNamespace:
        if self._name == "platform_tenant_data_counts":
            return SimpleNamespace(data=dict(self._admin.counts))
        if self._name != "platform_delete_tenant_data":
            raise AssertionError(f"Unexpected RPC: {self._name}")
        if self._admin.org is None:
            return SimpleNamespace(data={"status": "not_found", "deleted": False})
        if self._params["p_confirm_slug"] != self._admin.org["slug"]:
            return SimpleNamespace(data={"status": "confirmation_mismatch", "deleted": False})
        org = self._admin.org
        self._admin.org = None
        return SimpleNamespace(
            data={
                "status": "deleted",
                "deleted": True,
                "tenant_id": org["id"],
                "tenant_slug": org["slug"],
                "tenant_name": org["name"],
                "table_counts": dict(self._admin.counts),
                "auth_user_ids": [],
                "organization_deleted": 1,
            }
        )


class _FakePlatformQuery:
    def __init__(self, admin: _FakePlatformAdmin, table_name: str) -> None:
        self._admin = admin
        self._table_name = table_name
        self._single = False

    def select(self, *args: object, **kwargs: object) -> _FakePlatformQuery:
        return self

    def eq(self, *args: object, **kwargs: object) -> _FakePlatformQuery:
        return self

    def maybe_single(self) -> _FakePlatformQuery:
        self._single = True
        return self

    def limit(self, *args: object, **kwargs: object) -> _FakePlatformQuery:
        return self

    def execute(self) -> SimpleNamespace:
        if self._table_name != "organizations":
            raise AssertionError(f"Unexpected table access: {self._table_name}")
        return SimpleNamespace(
            data=self._admin.org if self._single else [self._admin.org],
            count=1 if self._admin.org else 0,
        )


def test_platform_overview_requires_platform_role() -> None:
    admin = get_supabase_admin()
    user_response = admin.table("users").select("id, tenant_id").limit(1).execute()
    user = user_response.data[0] if user_response.data else None
    if user is None:
        pytest.skip("real Supabase user is required for role guard verification")
    assert user is not None

    headers = {
        "Authorization": (
            "Bearer "
            + _mint_token(
                "11111111-1111-1111-1111-111111111111", user["tenant_id"], "transformation_office"
            )
        )
    }

    response = client.get("/platform/overview", headers=headers)

    assert response.status_code == 403


def _checkout_payload() -> dict[str, object]:
    return {
        "organization_name": "Acceptance Billing Org",
        "organization_slug": "acceptance-billing-org",
        "admin_display_name": "Acceptance Admin",
        "admin_email": "acceptance@example.com",
        "initial_password": "Transmuter2026!",
        "planned_user_count": 25,
        "billing_interval": "month",
        "success_url": "https://example.com/success",
        "cancel_url": "https://example.com/cancel",
    }


def _stripe_signature_header(payload: bytes, timestamp: int | None = None) -> str:
    ts = timestamp or int(time.time())
    signed_payload = f"{ts}.".encode() + payload
    signature = hmac.new(
        settings.stripe_webhook_secret.encode(),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()
    return f"t={ts},v1={signature}"
