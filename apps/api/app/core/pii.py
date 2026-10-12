"""Mask contacts and canonical tenant display names at external AI boundaries."""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import Any

from supabase import Client

_EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\w.])\+?\d(?:[ \t().-]*\d){7,14}(?!\w|\.\d)")
_UUID = re.compile(
    r"(?<!\w)([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})(?!\w)",
    re.IGNORECASE,
)


def mask_pii(value: Any, known_names: Sequence[str] = ()) -> Any:
    """Return a masked copy, retaining structure and non-text business values."""
    if isinstance(value, str):
        text = _EMAIL.sub("[masked_email]", value)
        text = "".join(
            part if _UUID.fullmatch(part) else _PHONE.sub(_mask_phone, part)
            for part in _UUID.split(text)
        )
        for index, name in enumerate(
            sorted(set(known_names), key=lambda name: (-len(name), name.casefold(), name)), start=1
        ):
            if len(name.strip()) < 2:
                continue
            text = re.sub(
                rf"(?<!\w){re.escape(name)}(?!\w)",
                f"[User {index}]",
                text,
                flags=re.IGNORECASE,
            )
        return text
    if isinstance(value, dict):
        return {
            mask_pii(key, known_names): mask_pii(item, known_names) for key, item in value.items()
        }
    if isinstance(value, list):
        return [mask_pii(item, known_names) for item in value]
    if isinstance(value, tuple):
        return tuple(mask_pii(item, known_names) for item in value)
    return value


def _mask_phone(match: re.Match[str]) -> str:
    text = match.group(0)
    if re.fullmatch(r"20\d{2}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", text):
        return text
    # Financial decimals are business evidence, even when they have many digits.
    if re.fullmatch(r"\d+\.\d+", text):
        return text
    digits = re.sub(r"\D", "", text)
    return "[masked_phone]" if 8 <= len(digits) <= 15 else text


def tenant_display_names(client: Client, tenant_id: str) -> list[str] | None:
    """Load every tenant name; failure signals callers to skip external generation."""
    names: list[str] = []
    start = 0
    try:
        while True:
            result = (
                client.table("users")
                .select("display_name")
                .eq("tenant_id", tenant_id)
                .order("id")
                .range(start, start + 999)
                .execute()
            )
            rows = result.data or []
            names.extend(str(row["display_name"]) for row in rows if row.get("display_name"))
            if len(rows) < 1000:
                return names
            start += 1000
    except Exception:
        return None
