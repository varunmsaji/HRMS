import asyncio
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select, text

from hrms.core.db.locks import lock_company_login_code
from hrms.core.db.models.identity import Company, User
from hrms.core.db.session import get_session_factory
from hrms.modules.identity.schemas import CompanySummary, TokenResponseData
from hrms.modules.identity.service import IdentityService

from .test_registration_flow import _cleanup

VALID_PASSWORD = "CorrectHorse9"


def _payload(**overrides: Any) -> dict[str, Any]:
    unique = uuid4().hex[:10]
    body = {
        "name": f"Rollback Co {unique}",
        "admin_first_name": "Priya",
        "admin_last_name": "Sharma",
        "admin_email": f"rollback-{unique}@acme.example",
        "admin_password": VALID_PASSWORD,
    }
    body.update(overrides)
    return body


@pytest.mark.asyncio
async def test_registration_atomicity_rollback_on_late_failure(
    seeded_plan_catalogue: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Force a failure at the very last step (token issuance, after every other insert has
    happened) and prove the entire transaction — Company, User, and everything between —
    rolls back together, not just the failing step.

    Uses a locally-built client with `raise_app_exceptions=False`: the shared `client`
    fixture defaults to re-raising unhandled exceptions into the test (useful for catching
    bugs elsewhere), but that's exactly what this test deliberately triggers — a real
    deployed server (Starlette's `ServerErrorMiddleware`) would catch it and return 500,
    which is the behaviour under test here.
    """
    from entrypoints.api import app

    async def _boom(
        self: IdentityService,
        *,
        user_id: Any,
        company_id: Any,
        companies: list[CompanySummary],
        ip_address: str | None,
        user_agent: str | None,
        audit_action: str,
        token_family_id: Any = None,
        existing_session_id: Any = None,
    ) -> TokenResponseData:
        raise RuntimeError("simulated failure after all prior inserts")

    monkeypatch.setattr(IdentityService, "issue_tokens_for", _boom)

    payload = _payload()
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post("/v1/companies/register", json=payload)
    assert response.status_code == 500

    factory = get_session_factory()
    async with factory() as session:
        companies = (
            (await session.execute(select(Company).where(Company.name == payload["name"])))
            .scalars()
            .all()
        )
        assert companies == [], "Company must not survive a failure later in the transaction"

        users = (
            (
                await session.execute(
                    select(User).where(User.email == payload["admin_email"].lower())
                )
            )
            .scalars()
            .all()
        )
        assert users == [], "User must not survive a failure later in the transaction"


@pytest.mark.asyncio
async def test_similar_names_registering_together_both_succeed(
    client: AsyncClient, seeded_plan_catalogue: None
) -> None:
    """Both names shorten to the same company code. Held at the lock and let go together, the
    second must see the first one's code and take the next, not fail on the unique index."""
    base = uuid4().hex[:6].upper()
    payloads = [_payload(name=f"{base} {suffix}") for suffix in ("North", "South")]
    factory = get_session_factory()
    async with factory() as holder:
        await lock_company_login_code(holder)
        both = [
            asyncio.create_task(client.post("/v1/companies/register", json=p)) for p in payloads
        ]
        for _ in range(200):
            waiting = await holder.execute(
                text("SELECT count(*) FROM pg_locks WHERE locktype = 'advisory' AND NOT granted")
            )
            if waiting.scalar_one() >= 2:
                break
            await asyncio.sleep(0.02)
        else:
            raise AssertionError("the registrations never reached the lock")
        await holder.rollback()
    responses = await asyncio.gather(*both)
    try:
        assert [r.status_code for r in responses] == [201, 201], [r.text for r in responses]
        async with factory() as session:
            codes = (
                await session.execute(
                    select(Company.login_code).where(Company.name.like(f"{base} %"))
                )
            ).scalars()
            assert sorted(codes) == [base, f"{base}2"]
    finally:
        for payload, response in zip(payloads, responses, strict=True):
            if response.status_code != 201:
                continue
            async with factory() as session:
                user_id = (
                    await session.execute(
                        select(User.id).where(User.email == payload["admin_email"])
                    )
                ).scalar_one()
            await _cleanup(company_id=UUID(response.json()["data"]["company_id"]), user_id=user_id)
