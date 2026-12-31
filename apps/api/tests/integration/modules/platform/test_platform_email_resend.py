"""Platform console: which failed emails need attention, sending one again, and company names.

`email_log` is append-only, so rows stay behind: every test uses its own recipient and compares the
dashboard count before and after. `accepting_mail` stands in for a provider; nothing leaves the
machine."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import text

from hrms.core.db.session import get_session_factory
from hrms.modules.onboarding.email_sender import _Recording
from hrms.modules.platform.models import EmailLog, EmailOutbox

pytestmark = pytest.mark.asyncio

P = "/v1/platform"
HIDDEN = "http://x/accept-invite/[token-hidden]"


class _Accepting(_Recording):
    provider = "test"

    async def _deliver(self, **_: Any) -> None:
        return None


@pytest.fixture
def accepting_mail(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in ("identity.service", "onboarding.email_outbox"):
        monkeypatch.setattr(f"hrms.modules.{module}.get_email_sender", lambda _s: _Accepting())


def _address() -> str:
    return f"resend-{uuid4().hex[:10]}@example.com"


async def _log(
    to: str,
    *,
    status: str = "FAILED",
    kind: str = "attendance.send_for_company",
    body: str = "Plain body",
    company_id: UUID | None = None,
    age: timedelta = timedelta(hours=1),
) -> str:
    row_id = uuid4()
    async with get_session_factory()() as session:
        session.add(
            EmailLog(
                id=row_id,
                created_at=datetime.now(UTC) - age,
                kind=kind,
                provider="smtp",
                status=status,
                recipient=to,
                subject="Hello",
                text_body=body,
                html_body=f"<p>{body}</p>",
                company_id=company_id,
                failure_class="network" if status == "FAILED" else None,
            )
        )
        await session.commit()
    return str(row_id)


async def _rows(client: AsyncClient, admin: Any, to: str, **params: str) -> list[dict[str, Any]]:
    r = await client.get(f"{P}/emails", headers=admin.headers, params={"q": to, **params})
    assert r.status_code == 200, r.text
    return r.json()["data"]


async def _failed_count(client: AsyncClient, admin: Any) -> Any:
    r = await client.get(f"{P}/dashboard", headers=admin.headers)
    assert r.status_code == 200, r.text
    return r.json()["data"]["failed_emails_count"]


async def _resend(client: AsyncClient, admin: Any, email_id: str) -> Any:
    return await client.post(f"{P}/emails/{email_id}/resend", headers=admin.headers)


async def _audit_count(email_id: str) -> int:
    async with get_session_factory()() as session:
        return int(
            (
                await session.execute(
                    text(
                        "SELECT count(*) FROM platform_audit_log "
                        "WHERE action = 'EMAIL_RESENT' AND details->>'email_id' = :i"
                    ),
                    {"i": email_id},
                )
            ).scalar_one()
        )


async def test_a_failed_email_is_sent_again_and_the_warning_clears(
    client: AsyncClient, platform_admin: Any, make_tenant: Any, accepting_mail: None
) -> None:
    tenant = await make_tenant()
    to = _address()
    before = await _failed_count(client, platform_admin)
    email_id = await _log(to, company_id=tenant.company_id)

    (row,) = await _rows(client, platform_admin, to, status="NEEDS_ATTENTION")
    assert row["follow_up"] == "NEEDS_ATTENTION" and row["needs_company"] is False
    assert row["company_name"] == tenant.name
    assert await _failed_count(client, platform_admin) == before + 1

    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"result": "QUEUED"}

    newest, original = await _rows(client, platform_admin, to)
    assert newest["status"] == "ACCEPTED" and newest["kind"] == original["kind"]
    assert newest["company_name"] == tenant.name
    assert original["id"] == email_id and original["follow_up"] == "SENT_LATER"
    detail = await client.get(f"{P}/emails/{newest['id']}", headers=platform_admin.headers)
    assert detail.json()["data"]["text_body"] == "Plain body"
    assert detail.json()["data"]["company_name"] == tenant.name
    assert await _failed_count(client, platform_admin) == before
    assert await _audit_count(email_id) == 1

    again = await _resend(client, platform_admin, email_id)
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "EMAIL_NOT_RESENDABLE"
    assert len(await _rows(client, platform_admin, to)) == 2
    assert await _audit_count(email_id) == 1


async def test_two_clicks_at_once_send_one_email(
    client: AsyncClient, platform_admin: Any, accepting_mail: None
) -> None:
    for _ in range(5):  # the window is short, so try it several times
        to = _address()
        email_id = await _log(to)
        clicks = await asyncio.gather(
            *(_resend(client, platform_admin, email_id) for _ in range(4))
        )
        assert sorted(r.status_code for r in clicks) == [200, 409, 409, 409]
        assert len(await _rows(client, platform_admin, to)) == 2  # the failure, one new attempt


async def test_repeated_failures_of_one_email_count_once(
    client: AsyncClient, platform_admin: Any
) -> None:
    to = _address()
    before = await _failed_count(client, platform_admin)
    old = await _log(to, age=timedelta(hours=3))
    new = await _log(to, age=timedelta(hours=2))
    assert await _failed_count(client, platform_admin) == before + 1
    states = {r["id"]: r["follow_up"] for r in await _rows(client, platform_admin, to)}
    assert states == {old: "TRIED_AGAIN", new: "NEEDS_ATTENTION"}
    assert (await _resend(client, platform_admin, old)).status_code == 409


async def test_an_old_failure_is_not_warned_about(client: AsyncClient, platform_admin: Any) -> None:
    before = await _failed_count(client, platform_admin)
    await _log(_address(), age=timedelta(days=8))
    assert await _failed_count(client, platform_admin) == before


async def test_an_email_still_being_retried_is_left_alone(
    client: AsyncClient, platform_admin: Any
) -> None:
    to = _address()
    before = await _failed_count(client, platform_admin)
    email_id = await _log(to)
    outbox_id = uuid4()
    async with get_session_factory()() as session:
        session.add(
            EmailOutbox(
                id=outbox_id,
                message_id=f"test:{outbox_id}",
                kind="attendance.send_for_company",
                failure_kind="test",
                context={},
                recipient=to,
                subject="Hello",
                text_body="x",
                html_body="x",
                next_attempt_at=datetime.now(UTC) + timedelta(hours=1),
            )
        )
        await session.commit()
    try:
        (row,) = await _rows(client, platform_admin, to)
        assert row["follow_up"] == "RETRYING"
        assert await _failed_count(client, platform_admin) == before
        assert (await _resend(client, platform_admin, email_id)).status_code == 409
    finally:
        async with get_session_factory()() as session:
            await session.execute(
                text("DELETE FROM email_outbox WHERE id = :i"), {"i": str(outbox_id)}
            )
            await session.commit()


async def test_an_invitation_is_never_sent_with_a_dead_link(
    client: AsyncClient, platform_admin: Any
) -> None:
    to = _address()
    email_id = await _log(to, kind="account_invite._queue_invite_email", body=HIDDEN)
    (row,) = await _rows(client, platform_admin, to)
    assert row["needs_company"] is True
    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 409 and r.json()["error"]["code"] == "EMAIL_NEEDS_NEW_LINK"
    assert len(await _rows(client, platform_admin, to)) == 1


async def _tokens(table: str, user_id: UUID) -> int:
    async with get_session_factory()() as session:
        return int(
            (
                await session.execute(
                    text(f"SELECT count(*) FROM {table} WHERE user_id = :u"),  # noqa: S608
                    {"u": str(user_id)},
                )
            ).scalar_one()
        )


async def test_a_password_reset_gets_a_new_link(
    client: AsyncClient, platform_admin: Any, make_tenant: Any, accepting_mail: None
) -> None:
    tenant = await make_tenant()
    email_id = await _log(tenant.email, kind="identity.forgot_password", body=HIDDEN)
    before = await _tokens("password_reset_token", tenant.user_id)
    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 200, r.text
    assert r.json()["data"] == {"result": "SENT"}
    assert await _tokens("password_reset_token", tenant.user_id) == before + 1
    newest = (await _rows(client, platform_admin, tenant.email))[0]
    assert newest["kind"] == "identity.forgot_password" and newest["status"] == "ACCEPTED"


async def test_a_verification_email_gets_a_new_link_only_while_unverified(
    client: AsyncClient, platform_admin: Any, make_tenant: Any, accepting_mail: None
) -> None:
    kind = "identity.send_verification_email"
    waiting = await make_tenant(verified=False)
    # Registration itself is named after the company in the log.
    (sent,) = await _rows(client, platform_admin, waiting.email)
    assert sent["kind"] == kind and sent["company_name"] == waiting.name

    email_id = await _log(waiting.email, kind=kind, body=HIDDEN, age=timedelta(0))
    before = await _tokens("email_verification_token", waiting.user_id)
    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 200 and r.json()["data"] == {"result": "SENT"}
    assert await _tokens("email_verification_token", waiting.user_id) == before + 1

    done = await make_tenant()
    email_id = await _log(done.email, kind=kind, body=HIDDEN, age=timedelta(0))
    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 409 and "already verified" in r.json()["error"]["message"]

    unknown = await _log(_address(), kind=kind, body=HIDDEN)
    assert (await _resend(client, platform_admin, unknown)).status_code == 409


async def test_an_email_that_was_only_logged_still_needs_sending(
    client: AsyncClient, platform_admin: Any, make_tenant: Any
) -> None:
    """The suite's own sender is the logging one, which sends nothing."""
    to = _address()
    before = await _failed_count(client, platform_admin)
    email_id = await _log(to)
    for _ in range(2):
        assert (await _resend(client, platform_admin, email_id)).status_code == 200
    (row,) = await _rows(client, platform_admin, to, status="NEEDS_ATTENTION")
    assert row["id"] == email_id and row["follow_up"] == "NEEDS_ATTENTION"
    assert await _failed_count(client, platform_admin) == before + 1

    tenant = await make_tenant()
    reset_id = await _log(tenant.email, kind="identity.forgot_password", body=HIDDEN)
    r = await _resend(client, platform_admin, reset_id)
    assert r.status_code == 200 and r.json()["data"] == {"result": "LOGGED_ONLY"}


async def test_a_new_link_that_also_fails_is_reported(
    client: AsyncClient,
    platform_admin: Any,
    make_tenant: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _Broken:
        async def send(self, **_: Any) -> None:
            raise RuntimeError("mail is down")

    tenant = await make_tenant()
    email_id = await _log(tenant.email, kind="identity.forgot_password", body=HIDDEN)
    monkeypatch.setattr("hrms.modules.identity.service.get_email_sender", lambda _s: _Broken())
    r = await _resend(client, platform_admin, email_id)
    assert r.status_code == 200 and r.json()["data"] == {"result": "FAILED"}


async def test_company_status_emails_name_the_company(
    client: AsyncClient, platform_admin: Any, make_tenant: Any
) -> None:
    tenant = await make_tenant()
    r = await client.post(
        f"{P}/companies/{tenant.company_id}/approve", headers=platform_admin.headers, json={}
    )
    assert r.status_code == 200
    newest = (await _rows(client, platform_admin, tenant.email))[0]
    assert newest["kind"] == "platform._notify" and newest["company_name"] == tenant.name


async def test_only_a_super_admin_may_resend_or_see_the_count(
    client: AsyncClient, platform_admin: Any, plain_platform_admin: Any
) -> None:
    to = _address()
    email_id = await _log(to)
    assert (await client.post(f"{P}/emails/{email_id}/resend")).status_code == 401
    assert (await _resend(client, plain_platform_admin, email_id)).status_code == 403
    assert await _failed_count(client, plain_platform_admin) is None
    assert (await _resend(client, platform_admin, str(uuid4()))).status_code == 404
    accepted = await _log(to, status="ACCEPTED", kind="other.kind")
    assert (await _resend(client, platform_admin, accepted)).status_code == 409
