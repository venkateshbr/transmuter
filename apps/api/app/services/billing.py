"""Billing service — Stripe checkout and tenant provisioning."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from pydantic import EmailStr, TypeAdapter
from supabase import Client

from app.core.auth_metadata import build_auth_metadata_payload, verify_scoped_authorization
from app.core.config import settings
from app.core.crypto import decrypt_secret, encrypt_secret
from app.core.database import get_supabase_schema
from app.services.tenant_bootstrap import TenantBootstrapService

PLATFORM_TENANT_ID = "00000000-0000-0000-0000-000000000000"
STRIPE_PRICE_CONFIG_TABLE = "platform_billing_price_config"


@dataclass(frozen=True)
class BillingPlan:
    code: str
    name: str
    user_limit_min: int
    user_limit_max: int | None
    amount_cents: int | None
    currency: str
    billing_interval: str
    stripe_price_id: str


STRIPE_PRICE_PLACEHOLDER_PREFIXES = (
    "replace-with",
    "change-me",
    "todo",
)
STRIPE_PRICE_SECRET_PREFIXES = (
    "sk_",
    "rk_",
    "pk_",
    "whsec_",
)


STRIPE_PRICE_CONFIG_DEFAULTS: tuple[dict[str, Any], ...] = (
    {
        "env_key": "STRIPE_PRICE_TEAM_MONTHLY",
        "plan_code": "team",
        "plan_name": "Transmuter Team",
        "billing_interval": "month",
        "amount_cents": 99900,
        "currency": "usd",
        "settings_value": "stripe_price_team_monthly",
    },
    {
        "env_key": "STRIPE_PRICE_TEAM_ANNUAL",
        "plan_code": "team",
        "plan_name": "Transmuter Team",
        "billing_interval": "year",
        "amount_cents": 999000,
        "currency": "usd",
        "settings_value": "stripe_price_team_annual",
    },
    {
        "env_key": "STRIPE_PRICE_BUSINESS_MONTHLY",
        "plan_code": "business",
        "plan_name": "Transmuter Business",
        "billing_interval": "month",
        "amount_cents": 199900,
        "currency": "usd",
        "settings_value": "stripe_price_business_monthly",
    },
    {
        "env_key": "STRIPE_PRICE_BUSINESS_ANNUAL",
        "plan_code": "business",
        "plan_name": "Transmuter Business",
        "billing_interval": "year",
        "amount_cents": 1999000,
        "currency": "usd",
        "settings_value": "stripe_price_business_annual",
    },
)


def normalize_stripe_price_id(value: str) -> str:
    price_id = (value or "").strip()
    if not price_id:
        return ""
    lowered = price_id.lower()
    if any(lowered.startswith(prefix) for prefix in STRIPE_PRICE_PLACEHOLDER_PREFIXES):
        return ""
    if any(lowered.startswith(prefix) for prefix in STRIPE_PRICE_SECRET_PREFIXES):
        return ""
    return price_id


def validate_stripe_price_config_value(value: str | None) -> str | None:
    if value is None:
        return None
    price_id = (value or "").strip()
    if not price_id:
        return ""
    lowered = price_id.lower()
    if any(lowered.startswith(prefix) for prefix in STRIPE_PRICE_PLACEHOLDER_PREFIXES):
        return ""
    if any(lowered.startswith(prefix) for prefix in STRIPE_PRICE_SECRET_PREFIXES):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Stripe Price ID must start with price_",
        )
    if not price_id.startswith("price_"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Stripe Price ID must start with price_",
        )
    return price_id


def select_billing_plan(
    planned_user_count: int,
    billing_interval: str = "month",
    client: Client | None = None,
) -> BillingPlan:
    if billing_interval not in {"month", "year"}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported billing interval"
        )
    if planned_user_count <= 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Planned users must be greater than zero",
        )
    if planned_user_count <= 50:
        return _billing_plan_from_config("team", billing_interval, 1, 50, client)
    if planned_user_count <= 100:
        return _billing_plan_from_config("business", billing_interval, 51, 100, client)
    raise HTTPException(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        detail="Plans above 100 users require enterprise pricing. Please contact sales.",
    )


def public_plan_catalog() -> list[dict[str, Any]]:
    return [
        {
            "code": "team",
            "name": "Transmuter Team",
            "user_limit_min": 1,
            "user_limit_max": 50,
            "monthly_amount_cents": 99900,
            "annual_amount_cents": 999000,
            "currency": "usd",
            "checkout_enabled": True,
        },
        {
            "code": "business",
            "name": "Transmuter Business",
            "user_limit_min": 51,
            "user_limit_max": 100,
            "monthly_amount_cents": 199900,
            "annual_amount_cents": 1999000,
            "currency": "usd",
            "checkout_enabled": True,
        },
        {
            "code": "enterprise",
            "name": "Transmuter Enterprise",
            "user_limit_min": 101,
            "user_limit_max": None,
            "monthly_amount_cents": None,
            "annual_amount_cents": None,
            "currency": "usd",
            "checkout_enabled": False,
        },
    ]


def stripe_price_configuration(client: Client | None = None) -> list[dict[str, Any]]:
    config = _environment_stripe_price_configuration()
    if client is None:
        return config

    rows = _load_platform_price_config_rows(client)
    if rows is None or not rows:
        return config

    by_key = {(row.get("plan_code"), row.get("billing_interval")): row for row in rows}
    merged: list[dict[str, Any]] = []
    for item in config:
        row = by_key.get((item["plan_code"], item["billing_interval"]))
        if not row:
            merged.append(item)
            continue
        raw_price_id = row.get("stripe_price_id")
        if raw_price_id is None:
            price_id = item["price_id"]
            source = "environment"
        else:
            price_id = normalize_stripe_price_id(str(raw_price_id)) or None
            source = "platform"
        merged.append(
            {
                **item,
                "plan_name": row.get("plan_name") or item["plan_name"],
                "amount_cents": row.get("amount_cents") or item["amount_cents"],
                "currency": row.get("currency") or item["currency"],
                "price_id": price_id,
                "configured": bool(price_id),
                "source": source,
                "updated_at": row.get("updated_at"),
                "updated_by": row.get("updated_by"),
            }
        )
    return merged


def update_platform_stripe_price_configuration(
    client: Client,
    items: list[dict[str, Any]],
    updated_by: str | None = None,
) -> list[dict[str, Any]]:
    rows = _load_platform_price_config_rows(client)
    if rows is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Platform Stripe price configuration table is not available",
        )

    defaults_by_key = {
        (item["plan_code"], item["billing_interval"]): item
        for item in _environment_stripe_price_configuration()
    }
    seen: set[tuple[str, str]] = set()
    payloads: list[dict[str, Any]] = []
    now = datetime.now(UTC).isoformat()
    for item in items:
        plan_code = str(item.get("plan_code") or "").strip().lower()
        billing_interval = str(item.get("billing_interval") or "").strip().lower()
        key = (plan_code, billing_interval)
        if key not in defaults_by_key:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Unsupported Stripe price configuration item",
            )
        if key in seen:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Duplicate Stripe price configuration item",
            )
        seen.add(key)
        default = defaults_by_key[key]
        price_id = validate_stripe_price_config_value(item.get("stripe_price_id"))
        payloads.append(
            {
                "tenant_id": PLATFORM_TENANT_ID,
                "plan_code": plan_code,
                "plan_name": default["plan_name"],
                "billing_interval": billing_interval,
                "amount_cents": default["amount_cents"],
                "currency": default["currency"],
                "stripe_price_id": price_id,
                "is_active": True,
                "updated_at": now,
                "updated_by": updated_by,
            }
        )

    if not payloads:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="At least one Stripe price configuration item is required",
        )

    client.table(STRIPE_PRICE_CONFIG_TABLE).upsert(
        payloads,
        on_conflict="tenant_id,plan_code,billing_interval",
    ).execute()
    return stripe_price_configuration(client)


def _billing_plan_from_config(
    code: str,
    billing_interval: str,
    user_limit_min: int,
    user_limit_max: int | None,
    client: Client | None,
) -> BillingPlan:
    config = next(
        item
        for item in stripe_price_configuration(client)
        if item["plan_code"] == code and item["billing_interval"] == billing_interval
    )
    return BillingPlan(
        code=code,
        name=config["plan_name"],
        user_limit_min=user_limit_min,
        user_limit_max=user_limit_max,
        amount_cents=config["amount_cents"],
        currency=config["currency"],
        billing_interval=billing_interval,
        stripe_price_id=config["price_id"] or "",
    )


def _environment_stripe_price_configuration() -> list[dict[str, Any]]:
    config = []
    for item in STRIPE_PRICE_CONFIG_DEFAULTS:
        price_id = normalize_stripe_price_id(str(getattr(settings, item["settings_value"]) or ""))
        config.append(
            {
                "env_key": item["env_key"],
                "plan_code": item["plan_code"],
                "plan_name": item["plan_name"],
                "billing_interval": item["billing_interval"],
                "amount_cents": item["amount_cents"],
                "currency": item["currency"],
                "price_id": price_id or None,
                "configured": bool(price_id),
                "source": "environment",
                "updated_at": None,
                "updated_by": None,
            }
        )
    return config


def _load_platform_price_config_rows(client: Client) -> list[dict[str, Any]] | None:
    try:
        response = (
            client.table(STRIPE_PRICE_CONFIG_TABLE)
            .select(
                "tenant_id,plan_code,plan_name,billing_interval,amount_cents,currency,"
                "stripe_price_id,is_active,updated_at,updated_by"
            )
            .eq("tenant_id", PLATFORM_TENANT_ID)
            .eq("is_active", True)
            .order("plan_code")
            .order("billing_interval")
            .execute()
        )
    except Exception as exc:
        if _is_missing_platform_price_config_table(exc):
            return None
        raise
    return response.data or []


def _is_missing_platform_price_config_table(exc: Exception) -> bool:
    text = str(exc).lower()
    return STRIPE_PRICE_CONFIG_TABLE in text and (
        "could not find" in text or "does not exist" in text or "schema cache" in text
    )


class BillingProvisioningService:
    def __init__(self, client: Client) -> None:
        self._client = client

    def create_signup_intent(
        self,
        *,
        organization_name: str,
        organization_slug: str,
        admin_display_name: str,
        admin_email: str,
        initial_password: str,
        planned_user_count: int,
        billing_interval: str = "month",
    ) -> dict[str, Any]:
        try:
            encrypted_password = encrypt_secret(initial_password)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Secure signup credential storage is not configured",
            ) from exc
        plan = select_billing_plan(planned_user_count, billing_interval, self._client)
        self._assert_signup_email_available(admin_email)
        org = self._ensure_pending_organization(
            name=organization_name,
            slug=organization_slug,
            planned_user_count=planned_user_count,
            plan=plan,
        )
        plan_record = self._ensure_subscription_plan(tenant_id=org["id"], plan=plan)
        now = datetime.now(UTC).isoformat()
        result = (
            self._client.table("signup_intents")
            .insert(
                {
                    "tenant_id": org["id"],
                    "organization_name": organization_name,
                    "organization_slug": organization_slug,
                    "admin_email": str(self._email(admin_email)),
                    "admin_display_name": admin_display_name,
                    "planned_user_count": planned_user_count,
                    "plan_code": plan.code,
                    "billing_interval": plan.billing_interval,
                    "status": "pending_checkout",
                    "metadata": {
                        "subscription_plan_id": plan_record["id"],
                        "initial_password_encrypted": encrypted_password,
                        "application_origin": settings.app_public_url.rstrip("/"),
                        "application_schema": get_supabase_schema(),
                    },
                    "updated_at": now,
                }
            )
            .execute()
        )
        intent = result.data[0]
        return {"intent": intent, "organization": org, "plan": plan, "plan_record": plan_record}

    def mark_checkout_failed(self, signup_intent_id: str, detail: str) -> None:
        if not signup_intent_id:
            return
        intent = self._get_signup_intent(signup_intent_id)
        if not intent:
            return
        self._client.table("signup_intents").update(
            {
                "status": "provisioning_failed",
                "metadata": {
                    **self._protect_signup_metadata(intent.get("metadata") or {}),
                    "provisioning_error": detail,
                },
                "updated_at": datetime.now(UTC).isoformat(),
            }
        ).eq("id", signup_intent_id).execute()

    def mark_checkout_created(
        self,
        *,
        signup_intent_id: str,
        checkout_session_id: str,
        checkout_url: str,
    ) -> None:
        now = datetime.now(UTC).isoformat()
        intent = self._get_signup_intent(signup_intent_id)
        self._client.table("signup_intents").update(
            {
                "status": "checkout_created",
                "stripe_checkout_session_id": checkout_session_id,
                "metadata": {**(intent.get("metadata") or {}), "checkout_url": checkout_url},
                "updated_at": now,
            }
        ).eq("id", signup_intent_id).execute()

    def provision_checkout_session(self, session: dict[str, Any]) -> dict[str, Any]:
        metadata = session.get("metadata") or {}
        signup_intent_id = str(metadata.get("signup_intent_id") or "").strip()
        intent = self._get_signup_intent(signup_intent_id) if signup_intent_id else None
        # Stripe accounts can deliver events from other apps and environments.
        # Provider metadata cannot substitute for this schema's local intent.
        if not intent or not self._signup_intent_matches_environment(intent):
            return {"provisioning_status": "signup_intent_not_matched"}
        if not session.get("id") or session["id"] != intent.get("stripe_checkout_session_id"):
            return {"provisioning_status": "checkout_session_not_matched"}
        if session.get("status") != "complete" or session.get("payment_status") != "paid":
            return {"provisioning_status": "pending_payment"}
        organization_name = self._require_metadata(intent, "organization_name")
        organization_slug = self._require_metadata(intent, "organization_slug")
        admin_display_name = self._require_metadata(intent, "admin_display_name")
        admin_email = self._email(self._require_metadata(intent, "admin_email"))
        planned_user_count = int(intent["planned_user_count"])
        credential_metadata = intent.get("metadata") or {}
        initial_password = (
            decrypt_secret(credential_metadata.get("initial_password_encrypted"))
            if credential_metadata.get("initial_password_encrypted")
            else str(credential_metadata.get("initial_password") or "")
        ) or ""
        if credential_metadata.get("initial_password_encrypted") and not initial_password:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Signup credential could not be recovered securely",
            )

        org = self._ensure_organization(
            name=organization_name,
            slug=organization_slug,
            session=session,
            planned_user_count=planned_user_count,
            tenant_id=(intent or {}).get("tenant_id"),
        )
        user_id = self._ensure_initial_admin(
            tenant_id=org["id"],
            email=str(admin_email),
            display_name=admin_display_name,
            password=initial_password,
        )
        if intent:
            self._clear_signup_initial_password(intent)
        subscription = self._upsert_tenant_subscription(
            tenant_id=org["id"],
            session=session,
            signup_intent=intent,
            planned_user_count=planned_user_count,
        )
        TenantBootstrapService(self._client).bootstrap_tenant(org["id"])
        if intent:
            self._client.table("signup_intents").update(
                {
                    "status": "provisioned",
                    "stripe_customer_id": session.get("customer"),
                    "stripe_subscription_id": session.get("subscription"),
                    "updated_at": datetime.now(UTC).isoformat(),
                }
            ).eq("id", intent["id"]).execute()
        return {
            "tenant_id": org["id"],
            "organization_slug": org["slug"],
            "initial_admin_user_id": user_id,
            "tenant_subscription_id": subscription["id"],
            "provisioning_status": "provisioned",
        }

    def sync_subscription_event(self, subscription: dict[str, Any]) -> dict[str, Any]:
        subscription_id = str(subscription.get("id") or "")
        customer_id = str(subscription.get("customer") or "")
        if not subscription_id or not customer_id:
            return {"provisioning_status": "subscription_not_matched"}
        response = (
            self._client.table("tenant_subscriptions")
            .select("*")
            .eq("stripe_subscription_id", subscription_id)
            .eq("stripe_customer_id", customer_id)
            .maybe_single()
            .execute()
        )
        existing = response.data if response else None
        if not existing:
            return {"provisioning_status": "subscription_not_matched"}

        # Account-wide events and copied records cannot establish environment
        # ownership. Bind the exact pair to its provisioned local intent and
        # the origin recorded in the provider-verified checkout session.
        metadata = subscription.get("metadata") or {}
        intent_id = str(metadata.get("signup_intent_id") or "")
        intent = self._get_signup_intent(intent_id)
        checkout = (existing.get("metadata") or {}).get("checkout_session") or {}
        if (
            not intent
            or not self._signup_intent_matches_environment(intent)
            or intent.get("status") != "provisioned"
            or existing.get("signup_intent_id") != intent_id
            or existing.get("stripe_checkout_session_id") != checkout.get("id")
            or metadata.get("tenant_id") != existing["tenant_id"]
            or intent.get("tenant_id") != existing["tenant_id"]
            or intent.get("stripe_subscription_id") != subscription_id
            or intent.get("stripe_customer_id") != customer_id
            or intent.get("stripe_checkout_session_id") != checkout.get("id")
            or checkout.get("subscription") != subscription_id
            or checkout.get("customer") != customer_id
            or (checkout.get("metadata") or {}).get("signup_intent_id") != intent_id
        ):
            return {"provisioning_status": "subscription_not_matched"}
        try:
            checkout_origin = urlsplit(str(checkout.get("success_url") or ""))
            app_origin = urlsplit(settings.app_public_url)
        except ValueError:
            return {"provisioning_status": "subscription_not_matched"}
        if checkout_origin.scheme not in {"http", "https"} or (
            checkout_origin.scheme.lower(),
            checkout_origin.netloc.lower(),
        ) != (app_origin.scheme.lower(), app_origin.netloc.lower()):
            return {"provisioning_status": "subscription_not_matched"}

        update = {
            "status": subscription.get("status") or existing.get("status"),
            "stripe_subscription_id": subscription_id,
            "stripe_customer_id": customer_id,
            "current_period_end": self._stripe_timestamp(subscription.get("current_period_end")),
            "cancel_at_period_end": bool(subscription.get("cancel_at_period_end") or False),
            "metadata": {
                **(existing.get("metadata") or {}),
                "last_subscription_event": subscription,
            },
            "updated_at": datetime.now(UTC).isoformat(),
        }
        result = (
            self._client.table("tenant_subscriptions")
            .update(update)
            .eq("id", existing["id"])
            .eq("tenant_id", existing["tenant_id"])
            .eq("stripe_subscription_id", subscription_id)
            .eq("stripe_customer_id", customer_id)
            .execute()
        )
        if not result.data:
            return {"provisioning_status": "subscription_not_matched"}
        return {
            "provisioning_status": "subscription_synced",
            "tenant_id": existing["tenant_id"],
            "tenant_subscription_id": result.data[0]["id"],
        }

    def _ensure_pending_organization(
        self,
        *,
        name: str,
        slug: str,
        planned_user_count: int,
        plan: BillingPlan,
    ) -> dict[str, Any]:
        existing = (
            self._client.table("organizations")
            .select("*")
            .eq("slug", slug)
            .maybe_single()
            .execute()
        )
        now = datetime.now(UTC).isoformat()
        billing_settings = self._billing_settings(
            session={},
            planned_user_count=planned_user_count,
            subscription_status="pending_checkout",
            plan=plan,
        )
        if existing and existing.data:
            org = existing.data
            users = (
                self._client.table("users")
                .select("id", count="exact")
                .eq("tenant_id", org["id"])
                .execute()
            )
            subscription = (
                self._client.table("tenant_subscriptions")
                .select("id,status")
                .eq("tenant_id", org["id"])
                .maybe_single()
                .execute()
            )
            if (users.count or 0) > 0 or (
                subscription
                and subscription.data
                and subscription.data.get("status") not in {"not_configured", "pending_checkout"}
            ):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Organization slug is already in use",
                )
            settings = org.get("settings") or {}
            settings["billing"] = {**settings.get("billing", {}), **billing_settings}
            result = (
                self._client.table("organizations")
                .update({"name": name, "settings": settings, "updated_at": now})
                .eq("id", org["id"])
                .execute()
            )
            return result.data[0] if result.data else {**org, "settings": settings}

        org_id = str(uuid4())
        result = (
            self._client.table("organizations")
            .insert(
                {
                    "id": org_id,
                    "name": name,
                    "slug": slug,
                    "settings": {
                        "billing": billing_settings,
                        "nudge_overdue_days": 7,
                        "nudge_nuclear_days": 14,
                    },
                }
            )
            .execute()
        )
        return result.data[0] if result.data else {"id": org_id, "name": name, "slug": slug}

    def _ensure_subscription_plan(self, *, tenant_id: str, plan: BillingPlan) -> dict[str, Any]:
        payload = {
            "tenant_id": tenant_id,
            "code": plan.code,
            "name": plan.name,
            "user_limit_min": plan.user_limit_min,
            "user_limit_max": plan.user_limit_max,
            "amount_cents": plan.amount_cents,
            "currency": plan.currency,
            "billing_interval": plan.billing_interval,
            "stripe_price_id": plan.stripe_price_id or None,
            "is_active": True,
            "updated_at": datetime.now(UTC).isoformat(),
        }
        existing = (
            self._client.table("subscription_plans")
            .select("*")
            .eq("tenant_id", tenant_id)
            .eq("code", plan.code)
            .eq("billing_interval", plan.billing_interval)
            .maybe_single()
            .execute()
        )
        if existing and existing.data:
            result = (
                self._client.table("subscription_plans")
                .update(payload)
                .eq("id", existing.data["id"])
                .execute()
            )
            return result.data[0] if result.data else {**existing.data, **payload}
        result = self._client.table("subscription_plans").insert(payload).execute()
        return result.data[0]

    @staticmethod
    def _signup_intent_matches_environment(intent: dict[str, Any]) -> bool:
        metadata = intent.get("metadata") or {}
        return (
            metadata.get("application_origin") == settings.app_public_url.rstrip("/")
            and metadata.get("application_schema") == get_supabase_schema()
        )

    def _get_signup_intent(self, signup_intent_id: str) -> dict[str, Any] | None:
        try:
            UUID(signup_intent_id)
        except (ValueError, TypeError):
            return None
        response = (
            self._client.table("signup_intents")
            .select("*")
            .eq("id", signup_intent_id)
            .maybe_single()
            .execute()
        )
        return response.data if response else None

    def _ensure_organization(
        self,
        *,
        name: str,
        slug: str,
        session: dict[str, Any],
        planned_user_count: int,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        query = self._client.table("organizations").select("*")
        existing = (
            query.eq("id", tenant_id).maybe_single().execute()
            if tenant_id
            else query.eq("slug", slug).maybe_single().execute()
        )
        now = datetime.now(UTC).isoformat()
        billing_settings = self._billing_settings(
            session=session,
            planned_user_count=planned_user_count,
            subscription_status=self._subscription_status(session),
        )

        if existing and existing.data:
            org = existing.data
            settings = org.get("settings") or {}
            settings["billing"] = {**settings.get("billing", {}), **billing_settings}
            result = (
                self._client.table("organizations")
                .update({"name": name, "settings": settings, "updated_at": now})
                .eq("id", org["id"])
                .execute()
            )
            return result.data[0] if result.data else {**org, "settings": settings}

        org_id = str(uuid4())
        result = (
            self._client.table("organizations")
            .insert(
                {
                    "id": org_id,
                    "name": name,
                    "slug": slug,
                    "settings": {
                        "billing": billing_settings,
                        "nudge_overdue_days": 7,
                        "nudge_nuclear_days": 14,
                    },
                }
            )
            .execute()
        )
        return result.data[0] if result.data else {"id": org_id, "name": name, "slug": slug}

    def _upsert_tenant_subscription(
        self,
        *,
        tenant_id: str,
        session: dict[str, Any],
        signup_intent: dict[str, Any] | None,
        planned_user_count: int,
    ) -> dict[str, Any]:
        plan_id = ((signup_intent or {}).get("metadata") or {}).get("subscription_plan_id")
        payload = {
            "tenant_id": tenant_id,
            "plan_id": plan_id,
            "signup_intent_id": (signup_intent or {}).get("id"),
            "provider": "stripe",
            "status": self._subscription_status(session),
            "checkout_status": session.get("status"),
            "payment_status": session.get("payment_status"),
            "planned_user_count": planned_user_count,
            "stripe_customer_id": session.get("customer"),
            "stripe_subscription_id": session.get("subscription"),
            "stripe_checkout_session_id": session.get("id"),
            "metadata": {"checkout_session": session},
            "updated_at": datetime.now(UTC).isoformat(),
        }
        existing = (
            self._client.table("tenant_subscriptions")
            .select("*")
            .eq("tenant_id", tenant_id)
            .maybe_single()
            .execute()
        )
        if existing and existing.data:
            result = (
                self._client.table("tenant_subscriptions")
                .update(payload)
                .eq("id", existing.data["id"])
                .execute()
            )
            return result.data[0] if result.data else {**existing.data, **payload}
        result = self._client.table("tenant_subscriptions").insert(payload).execute()
        return result.data[0]

    def _ensure_initial_admin(
        self, *, tenant_id: str, email: str, display_name: str, password: str
    ) -> str:
        existing_user = (
            self._client.table("users")
            .select("*")
            .eq("tenant_id", tenant_id)
            .eq("email", email)
            .maybe_single()
            .execute()
        )
        if existing_user and existing_user.data:
            previous = existing_user.data
            user_id = previous["id"]
            patch = {
                "display_name": display_name,
                "role": "transformation_office",
                "status": "active",
                "must_change_password": False,
                "onboarding_completed": False,
                "updated_at": datetime.now(UTC).isoformat(),
            }
            self._client.table("users").update(patch).eq("tenant_id", tenant_id).eq(
                "id", user_id
            ).execute()
            try:
                self._sync_initial_admin_auth(
                    user_id=str(user_id),
                    tenant_id=tenant_id,
                    display_name=display_name,
                )
            except HTTPException:
                rollback = {key: previous.get(key) for key in patch if key != "updated_at"}
                rollback["updated_at"] = datetime.now(UTC).isoformat()
                try:
                    self._client.table("users").update(rollback).eq("tenant_id", tenant_id).eq(
                        "id", user_id
                    ).execute()
                except Exception as rollback_exc:
                    raise HTTPException(
                        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                        detail=(
                            "Initial administrator and authentication metadata "
                            "could not be synchronized"
                        ),
                    ) from rollback_exc
                raise
            return user_id

        email_owner = (
            self._client.table("users")
            .select("id, tenant_id")
            .eq("email", email)
            .maybe_single()
            .execute()
        )
        if email_owner and email_owner.data and email_owner.data.get("tenant_id") != tenant_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Initial admin email already belongs to another tenant",
            )

        auth_user_id = self._ensure_auth_user_with_password(
            tenant_id=tenant_id,
            email=email,
            display_name=display_name,
            password=password,
        )
        self._client.table("users").insert(
            {
                "id": auth_user_id,
                "tenant_id": tenant_id,
                "email": email,
                "display_name": display_name,
                "title": "Initial Admin",
                "role": "transformation_office",
                "status": "active",
                "must_change_password": False,
                "onboarding_completed": False,
                "updated_at": datetime.now(UTC).isoformat(),
            }
        ).execute()
        return auth_user_id

    def _ensure_auth_user_with_password(
        self, *, tenant_id: str, email: str, display_name: str, password: str
    ) -> str:
        if not password:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Signup password is unavailable. Please restart checkout.",
            )
        if len(password) < 8:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Signup password does not meet the minimum length requirement.",
            )
        existing_id = self._find_auth_user_id(email)
        if existing_id:
            self._sync_initial_admin_auth(
                user_id=existing_id,
                tenant_id=tenant_id,
                display_name=display_name,
            )
            return existing_id

        metadata = build_auth_metadata_payload(
            None,
            authorization={
                "tenant_id": tenant_id,
                "role": "transformation_office",
            },
            profile={"display_name": display_name},
            scope=get_supabase_schema(),
        )
        response = self._client.auth.admin.create_user(
            {
                "email": email,
                "password": password,
                "email_confirm": True,
                **metadata,
            }
        )
        return str(response.user.id)

    def _sync_initial_admin_auth(
        self,
        *,
        user_id: str,
        tenant_id: str,
        display_name: str,
    ) -> None:
        try:
            admin = self._client.auth.admin
            scope = get_supabase_schema()
            authorization = {
                "tenant_id": tenant_id,
                "role": "transformation_office",
            }
            metadata = build_auth_metadata_payload(
                user_id,
                authorization=authorization,
                profile={"display_name": display_name},
                scope=scope,
            )
            admin.update_user_by_id(user_id, metadata)
            verify_scoped_authorization(
                admin,
                user_id,
                scope=scope,
                authorization=authorization,
            )
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Initial administrator authentication metadata could not be synchronized",
            ) from exc

    def _assert_signup_email_available(self, email: str) -> None:
        normalized = str(self._email(email))
        existing_user = (
            self._client.table("users")
            .select("id, tenant_id")
            .eq("email", normalized)
            .maybe_single()
            .execute()
        )
        if existing_user and existing_user.data:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Initial admin email already belongs to an existing workspace",
            )
        if self._find_auth_user_id(normalized):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Initial admin email already has an account. Sign in or use another email.",
            )

    def _find_auth_user_id(self, email: str) -> str | None:
        page = 1
        per_page = 100
        while True:
            users = self._client.auth.admin.list_users(page=page, per_page=per_page)
            for user in users:
                if getattr(user, "email", None) == email:
                    return str(user.id)
            if len(users) < per_page:
                return None
            page += 1

    def _clear_signup_initial_password(self, intent: dict[str, Any]) -> None:
        metadata = dict(intent.get("metadata") or {})
        metadata.pop("initial_password", None)
        metadata.pop("initial_password_encrypted", None)
        intent["metadata"] = metadata
        self._client.table("signup_intents").update(
            {
                "metadata": metadata,
                "updated_at": datetime.now(UTC).isoformat(),
            }
        ).eq("id", intent["id"]).execute()

    @staticmethod
    def _protect_signup_metadata(metadata: dict[str, Any]) -> dict[str, Any]:
        """Protect legacy pending credentials while preserving retry metadata."""
        protected = dict(metadata)
        plaintext = protected.pop("initial_password", None)
        if plaintext and not protected.get("initial_password_encrypted"):
            try:
                protected["initial_password_encrypted"] = encrypt_secret(str(plaintext))
            except ValueError:
                # An old deployment without a key must not retain plaintext
                # after a failure. New signups fail before any DB writes.
                protected.pop("initial_password_encrypted", None)
        return protected

    @staticmethod
    def _require_metadata(metadata: dict[str, Any], key: str) -> str:
        value = str(metadata.get(key) or "").strip()
        if not value:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Missing checkout metadata: {key}",
            )
        return value

    @staticmethod
    def _int_metadata(metadata: dict[str, Any], key: str, *, default: int) -> int:
        try:
            return max(1, int(metadata.get(key) or default))
        except (TypeError, ValueError):
            return default

    @staticmethod
    def _email(value: str) -> EmailStr:
        return TypeAdapter(EmailStr).validate_python(value)

    @staticmethod
    def _subscription_status(session: dict[str, Any]) -> str:
        if session.get("payment_status") == "paid" and session.get("subscription"):
            return "active"
        return "pending_stripe_sync"

    @staticmethod
    def _stripe_timestamp(value: Any) -> str | None:
        try:
            return datetime.fromtimestamp(int(value), UTC).isoformat()
        except (TypeError, ValueError, OSError):
            return None

    @staticmethod
    def _billing_settings(
        *,
        session: dict[str, Any],
        planned_user_count: int,
        subscription_status: str,
        plan: BillingPlan | None = None,
    ) -> dict[str, Any]:
        now = datetime.now(UTC).isoformat()
        return {
            "provider": "stripe",
            "checkout_session_id": session.get("id"),
            "customer_id": session.get("customer"),
            "subscription_id": session.get("subscription"),
            "subscription_status": subscription_status,
            "checkout_status": session.get("status"),
            "payment_status": session.get("payment_status"),
            "planned_user_count": planned_user_count,
            "plan_code": plan.code if plan else None,
            "plan_name": plan.name if plan else None,
            "amount_cents": plan.amount_cents if plan else None,
            "price_per_user_cents": None,
            "currency": (plan.currency if plan else "usd"),
            "billing_interval": (plan.billing_interval if plan else "month"),
            "last_event_at": now,
        }
