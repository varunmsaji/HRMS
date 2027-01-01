"""What a `platform_audit_log` entry changed, taken from its stored `details`.

Only the fields named here are ever returned, never the stored JSON itself. The table is
append-only, so rows written by older versions stay as they are: a value that is missing or has an
unexpected shape is left out instead of failing the page."""

from collections.abc import Mapping
from datetime import datetime
from typing import Any

from hrms.modules.platform.schemas import (
    AuditDateChange,
    AuditDetails,
    AuditNumberChange,
    AuditTextChange,
)


def plan_codes(details: Mapping[str, Any] | None) -> set[str]:
    """The plan codes an entry mentions, so that their names can be looked up together."""
    change = _change(details, "plan_code")
    return {c for c in (_text(change, "from"), _text(change, "to")) if c} if change else set()


def read_details(
    details: Mapping[str, Any] | None,
    *,
    plan_names: Mapping[str, str],
    include_restricted: bool,
) -> AuditDetails | None:
    """`include_restricted` adds what only a super admin can see elsewhere in the console: other
    platform admins (the Platform admins page) and emails (the Emails page)."""
    if not isinstance(details, Mapping):
        return None
    result = AuditDetails()
    if (plan := _change(details, "plan_code")) is not None:
        before, after = _text(plan, "from"), _text(plan, "to")
        result.plan = AuditTextChange(
            before=plan_names.get(before, before) if before else None,
            after=plan_names.get(after, after) if after else None,
        )
    if (seats := _change(details, "seat_limit_override")) is not None:
        result.seat_limit = AuditNumberChange(
            before=_number(seats, "from"), after=_number(seats, "to")
        )
    # Older versions stored only the new date, as a plain string.
    trial = details.get("trial_ends_at")
    if isinstance(trial, str):
        trial = {"to": trial}
    if isinstance(trial, Mapping) and (new_end := _date(trial, "to")) is not None:
        result.trial_ends_at = AuditDateChange(before=_date(trial, "from"), after=new_end)
    if include_restricted:
        result.admin_username = _text(details, "username")
        result.admin_role = _text(details, "role")
        result.email_kind = _text(details, "kind")
    return result if result.model_dump(exclude_none=True) else None


def _change(details: Mapping[str, Any] | None, key: str) -> Mapping[str, Any] | None:
    value = details.get(key) if isinstance(details, Mapping) else None
    return value if isinstance(value, Mapping) and "to" in value else None


def _text(source: Mapping[str, Any], key: str) -> str | None:
    value = source.get(key)
    return value if isinstance(value, str) else None


def _number(source: Mapping[str, Any], key: str) -> int | None:
    value = source.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _date(source: Mapping[str, Any], key: str) -> datetime | None:
    try:
        return datetime.fromisoformat(_text(source, key) or "")
    except ValueError:
        return None
