"""#615: signed subscription events against a running, strictly local API/DB.

Requires RUN_REAL_ACCEPTANCE=1, RUN_REAL_BILLING_WEBHOOK_ACCEPTANCE=1 and an
API configured with the same ephemeral TRANSMUTER_TEST_STRIPE_WEBHOOK_SECRET.
No Stripe/provider network call is made. Fixtures are committed for API visibility
and removed by their own UUIDs; this test never resets existing sample data.
"""

from __future__ import annotations

import copy
import hashlib
import hmac
import json
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
import psycopg
import pytest
from psycopg.types.json import Jsonb

pytestmark = pytest.mark.skipif(
    os.environ.get("RUN_REAL_ACCEPTANCE") != "1"
    or os.environ.get("RUN_REAL_BILLING_WEBHOOK_ACCEPTANCE") != "1",
    reason="signed live local billing acceptance requires both explicit opt-in flags",
)


@dataclass(frozen=True)
class BillingFixture:
    tenant_id: str
    other_tenant_id: str
    intent_id: str
    other_intent_id: str
    record_id: str
    subscription_id: str
    customer_id: str
    checkout: dict[str, Any]
    connection: psycopg.Connection
    api_url: str
    webhook_secret: str

    def event_subscription(self) -> dict[str, Any]:
        return {
            "id": self.subscription_id,
            "customer": self.customer_id,
            "status": "past_due",
            "cancel_at_period_end": True,
            "current_period_end": 1798761600,
            "metadata": {"signup_intent_id": self.intent_id, "tenant_id": self.tenant_id},
        }


def _snapshot(connection: psycopg.Connection) -> dict[str, dict[str, str]]:
    """Compare persisted bytes through hashes, without exposing fixture credentials."""
    snapshots: dict[str, dict[str, str]] = {}
    for table in ("organizations", "users", "signup_intents", "tenant_subscriptions"):
        rows = connection.execute(
            f"select id, to_jsonb(t) from public.{table} t order by id"
        ).fetchall()
        snapshots[table] = {
            str(row_id): hashlib.sha256(
                json.dumps(row, sort_keys=True, default=str).encode()
            ).hexdigest()
            for row_id, row in rows
        }
    return snapshots


@pytest.fixture
def billing_fixture() -> Iterator[BillingFixture]:
    api_url = os.environ.get("TRANSMUTER_API_BASE_URL", "http://localhost:8000").rstrip("/")
    assert api_url in {"http://localhost:8000", "http://localhost:4300/api"}, "Local API only"
    database_url = os.environ.get("DATABASE_URL", "")
    database = urlsplit(database_url)
    assert database.scheme in {"postgres", "postgresql"}
    assert database.hostname in {"localhost", "127.0.0.1"} and database.port == 54322, (
        "Local CLI DB only"
    )
    assert database.path == "/postgres"
    secret = os.environ.get("TRANSMUTER_TEST_STRIPE_WEBHOOK_SECRET", "")
    assert secret.startswith("whsec_") and len(secret) >= 20, (
        "Provide the API's ephemeral test signing secret"
    )
    tenant_id, other_tenant_id, intent_id, other_intent_id, record_id, other_record_id = (
        str(uuid4()) for _ in range(6)
    )
    suffix = uuid4().hex
    subscription_id, customer_id = f"sub_local_615_{suffix}", f"cus_local_615_{suffix}"
    checkout = {
        "id": f"cs_test_local_615_{suffix}",
        "customer": customer_id,
        "subscription": subscription_id,
        "success_url": "http://localhost:4300/subscription/success?session_id={CHECKOUT_SESSION_ID}",
        "metadata": {"signup_intent_id": intent_id, "tenant_id": tenant_id},
    }
    with psycopg.connect(database_url, autocommit=True) as connection:
        with connection.transaction():
            for index, (tenant, intent, record) in enumerate(
                [
                    (tenant_id, intent_id, record_id),
                    (other_tenant_id, other_intent_id, other_record_id),
                ]
            ):
                slug = f"local-615-{suffix}-{index}"
                sub = subscription_id if index == 0 else f"sub_local_control_{suffix}"
                customer = customer_id if index == 0 else f"cus_local_control_{suffix}"
                stored_checkout = (
                    checkout
                    if index == 0
                    else {
                        **checkout,
                        "id": f"cs_test_control_{suffix}",
                        "subscription": sub,
                        "customer": customer,
                        "metadata": {"signup_intent_id": intent, "tenant_id": tenant},
                    }
                )
                connection.execute(
                    "insert into public.organizations (id,name,slug) values (%s,%s,%s)",
                    (tenant, "Synthetic local billing regression", slug),
                )
                connection.execute(
                    "insert into public.signup_intents (id,tenant_id,organization_name,organization_slug,"
                    "admin_email,admin_display_name,planned_user_count,plan_code,status,"
                    "stripe_checkout_session_id,stripe_customer_id,stripe_subscription_id,metadata) "
                    "values (%s,%s,%s,%s,%s,%s,10,'team','provisioned',%s,%s,%s,%s)",
                    (
                        intent,
                        tenant,
                        "Synthetic local billing regression",
                        slug,
                        f"{slug}@example.com",
                        "Synthetic fixture",
                        stored_checkout["id"],
                        customer,
                        sub,
                        Jsonb(
                            {
                                "application_origin": "http://localhost:4300",
                                "application_schema": "public",
                            }
                        ),
                    ),
                )
                connection.execute(
                    "insert into public.tenant_subscriptions (id,tenant_id,signup_intent_id,status,"
                    "stripe_subscription_id,stripe_customer_id,stripe_checkout_session_id,metadata) "
                    "values (%s,%s,%s,'active',%s,%s,%s,%s)",
                    (
                        record,
                        tenant,
                        intent,
                        sub,
                        customer,
                        stored_checkout["id"],
                        Jsonb({"checkout_session": stored_checkout}),
                    ),
                )
        fixture = BillingFixture(
            tenant_id,
            other_tenant_id,
            intent_id,
            other_intent_id,
            record_id,
            subscription_id,
            customer_id,
            checkout,
            connection,
            api_url,
            secret,
        )
        try:
            yield fixture
        finally:
            with connection.transaction():
                connection.execute(
                    "delete from public.tenant_subscriptions where id in (%s,%s)",
                    (record_id, other_record_id),
                )
                connection.execute(
                    "delete from public.signup_intents where id in (%s,%s)",
                    (intent_id, other_intent_id),
                )
                connection.execute(
                    "delete from public.organizations where id in (%s,%s)",
                    (tenant_id, other_tenant_id),
                )


def _send_event(
    fixture: BillingFixture,
    subscription: dict[str, Any],
    event_type: str = "customer.subscription.updated",
    *,
    valid_signature: bool = True,
) -> httpx.Response:
    payload = json.dumps(
        {
            "id": f"evt_local_615_{uuid4().hex}",
            "type": event_type,
            "data": {"object": subscription},
        },
        separators=(",", ":"),
    ).encode()
    timestamp = str(int(time.time()))
    signed = timestamp.encode() + b"." + payload
    signature = hmac.new(fixture.webhook_secret.encode(), signed, hashlib.sha256).hexdigest()
    if not valid_signature:
        signature = "0" * 64
    return httpx.post(
        f"{fixture.api_url}/billing/webhook",
        content=payload,
        headers={
            "Content-Type": "application/json",
            "Stripe-Signature": f"t={timestamp},v1={signature}",
        },
        timeout=30,
    )


NEGATIVE_CASES = [
    "missing_subscription",
    "missing_customer",
    "known_customer_foreign_subscription",
    "known_subscription_foreign_customer",
    "missing_metadata",
    "missing_intent",
    "invalid_intent",
    "foreign_intent",
    "foreign_event_tenant",
    "intent_not_provisioned",
    "intent_foreign_tenant",
    "intent_foreign_subscription",
    "intent_foreign_customer",
    "intent_foreign_checkout",
    "stored_intent_pointer",
    "checkout_foreign_subscription",
    "checkout_foreign_customer",
    "checkout_foreign_intent",
    "checkout_foreign_origin",
    "checkout_wrong_port",
    "checkout_missing_origin",
    "checkout_malformed_origin",
    "legacy_no_checkout",
    "stored_checkout_pointer",
    "intent_foreign_application_origin",
    "intent_foreign_application_schema",
    "intent_missing_application_origin",
    "intent_missing_application_schema",
    "intent_legacy_missing_ownership",
]


@pytest.mark.parametrize("case", NEGATIVE_CASES)
def test_signed_foreign_subscription_event_never_changes_local_rows(
    billing_fixture: BillingFixture, case: str
) -> None:
    fixture = billing_fixture
    event = fixture.event_subscription()
    checkout = copy.deepcopy(fixture.checkout)
    if case == "missing_subscription":
        event.pop("id")
    elif case == "missing_customer":
        event.pop("customer")
    elif case == "known_customer_foreign_subscription":
        event["id"] = "sub_foreign_environment"
    elif case == "known_subscription_foreign_customer":
        event["customer"] = "cus_foreign_environment"
    elif case == "missing_metadata":
        event.pop("metadata")
    elif case == "missing_intent":
        event["metadata"].pop("signup_intent_id")
    elif case == "invalid_intent":
        event["metadata"]["signup_intent_id"] = "not-a-uuid"
    elif case == "foreign_intent":
        event["metadata"]["signup_intent_id"] = str(uuid4())
    elif case == "foreign_event_tenant":
        event["metadata"]["tenant_id"] = fixture.other_tenant_id
    elif case in {
        "intent_foreign_application_origin",
        "intent_foreign_application_schema",
        "intent_missing_application_origin",
        "intent_missing_application_schema",
        "intent_legacy_missing_ownership",
    }:
        metadata = {"application_origin": "http://localhost:4300", "application_schema": "public"}
        if case == "intent_foreign_application_origin":
            metadata["application_origin"] = "https://transmuter-dev.ishirock.tech"
        elif case == "intent_foreign_application_schema":
            metadata["application_schema"] = "transmuter_dev"
        elif case == "intent_missing_application_origin":
            metadata.pop("application_origin")
        elif case == "intent_missing_application_schema":
            metadata.pop("application_schema")
        else:
            metadata = {}
        fixture.connection.execute(
            "update public.signup_intents set metadata=%s where id=%s",
            (Jsonb(metadata), fixture.intent_id),
        )
    elif case.startswith("intent_"):
        column, value = {
            "intent_not_provisioned": ("status", "failed"),
            "intent_foreign_tenant": ("tenant_id", fixture.other_tenant_id),
            "intent_foreign_subscription": ("stripe_subscription_id", "sub_foreign_environment"),
            "intent_foreign_customer": ("stripe_customer_id", "cus_foreign_environment"),
            "intent_foreign_checkout": (
                "stripe_checkout_session_id",
                "cs_test_foreign_environment",
            ),
        }[case]
        fixture.connection.execute(
            f"update public.signup_intents set {column}=%s where id=%s", (value, fixture.intent_id)
        )
    elif case == "stored_checkout_pointer":
        fixture.connection.execute(
            "update public.tenant_subscriptions set stripe_checkout_session_id=%s where id=%s",
            ("cs_test_foreign_environment", fixture.record_id),
        )
    elif case == "stored_intent_pointer":
        fixture.connection.execute(
            "update public.tenant_subscriptions set signup_intent_id=%s where id=%s",
            (fixture.other_intent_id, fixture.record_id),
        )
    elif case == "checkout_foreign_subscription":
        checkout["subscription"] = "sub_foreign_environment"
    elif case == "checkout_foreign_customer":
        checkout["customer"] = "cus_foreign_environment"
    elif case == "checkout_foreign_intent":
        checkout["metadata"]["signup_intent_id"] = fixture.other_intent_id
    elif case == "checkout_foreign_origin":
        checkout["success_url"] = "https://transmuter-dev.ishirock.tech/subscription/success"
    elif case == "checkout_wrong_port":
        checkout["success_url"] = "http://localhost:4301/subscription/success"
    elif case == "checkout_missing_origin":
        checkout.pop("success_url")
    elif case == "checkout_malformed_origin":
        checkout["success_url"] = "http://[broken"
    if case.startswith("checkout_") or case == "legacy_no_checkout":
        metadata = {} if case == "legacy_no_checkout" else {"checkout_session": checkout}
        fixture.connection.execute(
            "update public.tenant_subscriptions set metadata=%s where id=%s",
            (Jsonb(metadata), fixture.record_id),
        )
    before = _snapshot(fixture.connection)
    response = _send_event(fixture, event)
    assert response.status_code == 200
    assert response.json()["provisioning_status"] == "subscription_not_matched"
    assert _snapshot(fixture.connection) == before


def test_bad_signature_cannot_change_subscription(billing_fixture: BillingFixture) -> None:
    before = _snapshot(billing_fixture.connection)
    response = _send_event(
        billing_fixture, billing_fixture.event_subscription(), valid_signature=False
    )
    assert response.status_code == 400
    assert _snapshot(billing_fixture.connection) == before


def test_owned_subscription_updates_and_cancellation_preserve_provider_pair(
    billing_fixture: BillingFixture,
) -> None:
    fixture = billing_fixture
    for event_type, status, cancel in [
        ("customer.subscription.updated", "past_due", True),
        ("customer.subscription.deleted", "canceled", False),
    ]:
        before = _snapshot(fixture.connection)
        subscription = fixture.event_subscription()
        subscription.update(status=status, cancel_at_period_end=cancel)
        response = _send_event(fixture, subscription, event_type)
        assert response.status_code == 200
        assert response.json()["provisioning_status"] == "subscription_synced"
        assert response.json()["tenant_id"] == fixture.tenant_id
        row = fixture.connection.execute(
            "select status,stripe_subscription_id,stripe_customer_id,cancel_at_period_end,metadata "
            "from public.tenant_subscriptions where id=%s",
            (fixture.record_id,),
        ).fetchone()
        assert row is not None
        assert row[:4] == (status, fixture.subscription_id, fixture.customer_id, cancel)
        assert row[4]["checkout_session"] == fixture.checkout
        assert row[4]["last_subscription_event"] == subscription
        after = _snapshot(fixture.connection)
        before["tenant_subscriptions"].pop(fixture.record_id)
        after["tenant_subscriptions"].pop(fixture.record_id)
        assert after == before, "Only the exact owned subscription row may change"
