"""Shadow face-provider comparison through the real app, DB and RBAC. The primary and the shadow
are in-memory fakes. The point of this file is the safety rule: the shadow provider is only ever
observed - whatever it says, does or fails to do, the punch, the attempt log and the failed-attempt
count are exactly what the primary alone produces."""

import asyncio
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from entrypoints.api import app
from httpx import AsyncClient
from sqlalchemy import text
from tests.integration.modules.attendance.conftest import (
    FakeFaceProvider,
    FakePhotoStorage,
    run_deletion_worker,
)
from tests.integration.modules.attendance.test_face_enrollment import (
    _open,
    _submit,
    enroll_and_approve,
)
from tests.integration.modules.attendance.test_face_punch import (
    _attempts,
    _enrolled_self,
    _punch_count,
    face_punch,
)
from tests.integration.modules.platform.conftest import (
    _delete_platform_admin,
    _make_platform_admin,
)

from hrms.core.config.settings import get_settings
from hrms.core.db.session import get_session_factory, set_rls_company_id
from hrms.modules.attendance.dependencies import get_shadow_face_provider
from hrms.modules.attendance.face_verification import (
    FaceMatchResult,
    FaceProviderError,
    FaceProviderNoFaceError,
)

pytestmark = pytest.mark.asyncio

Tenant = tuple[dict[str, str], UUID]


@dataclass
class SlowFake(FakeFaceProvider):
    delay: float = 0.0

    async def verify(self, *, person_id: str, image: bytes, content_type: str) -> FaceMatchResult:
        await asyncio.sleep(self.delay)
        return await super().verify(person_id=person_id, image=image, content_type=content_type)


def _comparison_env(monkeypatch: pytest.MonkeyPatch, *, timeout: str = "2") -> None:
    for key, value in {
        "FACE_VERIFICATION_PROVIDER": "facepp",
        "FACEPP_API_KEY": "k",
        "FACEPP_API_SECRET": "s",
        "FACE_VERIFICATION_SHADOW_PROVIDER": "opensource",
        "FACE_PROVIDER_COMPARISON_ENABLED": "true",
        "FACE_OS_ENABLED": "true",
        "FACE_OS_MODEL_DIR": "/not-used",
        "FACE_PROVIDER_SHADOW_TIMEOUT_SECONDS": timeout,
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()


@pytest.fixture(autouse=True)
def _photo_storage(fake_photo_storage: FakePhotoStorage) -> None:
    """Enrollment stores review photos; keep them in memory for every test here."""


@pytest.fixture
def shadow(monkeypatch: pytest.MonkeyPatch) -> SlowFake:
    _comparison_env(monkeypatch)
    fake = SlowFake(provider_name="OPENSOURCE")
    fake.match_threshold = Decimal("0.45")  # type: ignore[attr-defined]  # the engine's own floor
    app.dependency_overrides[get_shadow_face_provider] = lambda: fake
    yield fake  # type: ignore[misc]
    app.dependency_overrides.pop(get_shadow_face_provider, None)
    monkeypatch.undo()
    get_settings.cache_clear()


async def _shadow_rows(company_id: UUID) -> list[dict[str, Any]]:
    async with get_session_factory()() as session:
        await set_rls_company_id(session, str(company_id))
        rows = await session.execute(text("SELECT * FROM face_shadow_enrollment"))
        return [dict(r._mapping) for r in rows]


async def _queued(company_id: UUID, reason: str) -> set[str]:
    """Provider persons queued for deletion for `reason`."""
    async with get_session_factory()() as session:
        await set_rls_company_id(session, str(company_id))
        rows = await session.execute(
            text(
                "SELECT resource_ref FROM face_external_deletion "
                "WHERE kind = 'PROVIDER_PERSON' AND reason = :r AND status = 'PENDING'"
            ),
            {"r": reason},
        )
        return {str(r[0]) for r in rows}


async def _comparisons(company_id: UUID) -> list[dict[str, Any]]:
    factory = get_session_factory()
    async with factory() as session:
        await set_rls_company_id(session, str(company_id))
        rows = await session.execute(
            text("SELECT * FROM face_verification_comparison ORDER BY created_at")
        )
        return [dict(r._mapping) for r in rows]


async def _setup(
    client: AsyncClient, face_tenant: Tenant, shadow: SlowFake, *, shadow_enrolled: bool = True
) -> tuple[dict[str, str], UUID, str]:
    """One ordinary enrollment; it covers the shadow engine too (unless that engine fails)."""
    _, company_id = face_tenant
    if not shadow_enrolled:
        shadow.fail_with["enroll"] = FaceProviderError("model missing")
    headers, employee_id = await _enrolled_self(client, face_tenant)
    shadow.fail_with.clear()
    shadow.calls.clear()
    return headers, company_id, employee_id


async def test_primary_match_shadow_match(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    shadow.match = FaceMatchResult("MATCHED", Decimal("0.6100"))

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    (row,) = await _comparisons(company_id)
    assert (row["primary_result"], row["shadow_result"]) == ("MATCHED", "MATCHED")
    assert row["results_agree"] is True
    assert row["primary_provider"] == "FACEPP" and row["shadow_provider"] == "OPENSOURCE"
    assert row["primary_score"] == Decimal("0.9700") and row["shadow_score"] == Decimal("0.6100")
    assert row["frames_compared"] == 3
    assert row["primary_latency_ms"] is not None and row["shadow_latency_ms"] is not None
    assert row["liveness_session_id"] is not None
    assert shadow.names() == ["verify"] * 3


async def test_shadow_reject_cannot_change_primary_match(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    shadow.match = FaceMatchResult("NO_MATCH", Decimal("0.1000"))

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    assert await _punch_count(client, headers) == 1
    (attempt,) = await _attempts(company_id)
    assert attempt["decision"] == "MATCHED" and attempt["punch_id"] is not None
    (row,) = await _comparisons(company_id)
    assert (row["primary_matched"], row["shadow_matched"], row["results_agree"]) == (
        True,
        False,
        False,
    )


async def test_shadow_match_cannot_change_primary_reject(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    fake_face_provider.match = FaceMatchResult("NO_MATCH", Decimal("0.85"))
    shadow.match = FaceMatchResult("MATCHED", Decimal("0.9900"))

    response = await face_punch(client, headers)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "FACE_NOT_MATCHED"
    assert await _punch_count(client, headers) == 0
    # Exactly the one rejected attempt the primary alone produces (it counts toward the lockout).
    (attempt,) = await _attempts(company_id)
    assert attempt["decision"] == "NO_MATCH" and attempt["punch_id"] is None
    (row,) = await _comparisons(company_id)
    assert (row["primary_result"], row["shadow_result"]) == ("NO_MATCH", "MATCHED")
    assert row["results_agree"] is False


async def test_shadow_error_cannot_fail_a_successful_punch(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    shadow.fail_with["verify"] = FaceProviderError("shadow exploded")

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    assert await _punch_count(client, headers) == 1
    (attempt,) = await _attempts(company_id)
    assert attempt["decision"] == "MATCHED"
    (row,) = await _comparisons(company_id)
    assert (row["shadow_result"], row["shadow_error"], row["results_agree"]) == (
        "ERROR",
        "PROVIDER_ERROR",
        None,
    )
    assert "shadow exploded" not in str(row)


async def test_shadow_unexpected_exception_cannot_fail_a_punch(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    shadow.fail_with["verify"] = RuntimeError("bug in adapter")

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    (row,) = await _comparisons(company_id)
    assert row["shadow_error"] == "UNEXPECTED"


async def test_shadow_timeout_cannot_alter_attendance_and_is_bounded(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    shadow: SlowFake,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _comparison_env(monkeypatch, timeout="0.3")
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    shadow.delay = 30

    started = asyncio.get_running_loop().time()
    response = await face_punch(client, headers)
    elapsed = asyncio.get_running_loop().time() - started

    assert response.status_code == 201, response.text
    assert elapsed < 10  # the 30s shadow did not hold the punch
    assert await _punch_count(client, headers) == 1
    (row,) = await _comparisons(company_id)
    assert (row["shadow_result"], row["shadow_timed_out"]) == ("TIMEOUT", True)


async def test_primary_provider_failure_keeps_existing_behaviour(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    fake_face_provider.fail_with["verify"] = FaceProviderError("primary down")

    response = await face_punch(client, headers)

    assert response.status_code == 502
    assert await _punch_count(client, headers) == 0
    (attempt,) = await _attempts(company_id)
    assert attempt["decision"] == "PROVIDER_ERROR"
    (row,) = await _comparisons(company_id)
    assert row["primary_error"] == "PROVIDER_ERROR" and row["results_agree"] is None


async def test_shadow_not_enrolled_is_recorded_and_harmless(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow, shadow_enrolled=False)

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    (row,) = await _comparisons(company_id)
    assert row["shadow_result"] == "NOT_ENROLLED" and row["results_agree"] is None
    assert shadow.calls == []


async def test_comparison_disabled_never_touches_the_shadow(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider
) -> None:
    """Default config (comparison off): the shadow provider is not even constructed."""
    _, company_id = face_tenant
    headers, _ = await _enrolled_self(client, face_tenant)
    get_settings.cache_clear()
    assert get_shadow_face_provider() is None

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    assert await _comparisons(company_id) == []


# -- enrollment: one submission covers both engines --------------------------------------------


async def test_one_enrollment_covers_both_engines(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    _, company_id = face_tenant
    _, employee_id = await _enrolled_self(client, face_tenant)

    (row,) = await _shadow_rows(company_id)
    assert str(row["employee_id"]) == employee_id and row["provider"] == "OPENSOURCE"
    assert row["consent_recorded_at"] is not None
    assert shadow.names() == ["enroll"] + ["add_reference_photo"] * 4


async def test_shadow_failure_never_fails_the_enrollment(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    _, company_id = face_tenant
    shadow.fail_with["add_reference_photo"] = RuntimeError("bug in adapter")
    headers, _ = await _enrolled_self(client, face_tenant)

    assert await _shadow_rows(company_id) == []
    assert shadow.names()[-1] == "delete_person"  # the half-made person is not left behind
    assert (await face_punch(client, headers)).status_code == 201


async def test_an_angle_the_shadow_cannot_read_is_skipped(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    _, company_id = face_tenant
    shadow.fail_with["add_reference_photo"] = FaceProviderNoFaceError("no face")
    await _enrolled_self(client, face_tenant)
    assert len(await _shadow_rows(company_id)) == 1


async def test_photos_are_never_sent_to_an_outside_shadow_provider(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    _, company_id = face_tenant
    shadow.provider_name = "AZURE"
    await _enrolled_self(client, face_tenant)
    assert shadow.calls == [] and await _shadow_rows(company_id) == []


async def test_deletion_worker_keeps_a_live_shadow_enrollment(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_photo_storage: FakePhotoStorage,
    shadow: SlowFake,
) -> None:
    """The crash-safety guard row comes due after the lease; it must not reap a person in use."""
    _, company_id = face_tenant
    await _enrolled_self(client, face_tenant)
    (row,) = await _shadow_rows(company_id)
    worker = FakeFaceProvider()

    await run_deletion_worker(
        company_id, worker, fake_photo_storage, now=datetime.now(UTC) + timedelta(hours=1)
    )

    assert row["provider_person_id"] not in [c[1].get("person_id") for c in worker.calls]


async def test_a_submission_refused_at_the_end_leaves_nothing_behind(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_photo_storage: FakePhotoStorage,
    shadow: SlowFake,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """HR cancels the window while the shadow engine is working: neither engine keeps a person."""
    admin, company_id = face_tenant
    me, employee_id = await _enrolled_self(client, face_tenant, enroll=False)
    assert (await _open(client, admin, employee_id)).status_code == 201
    enroll = shadow.enroll

    async def cancel_then_enroll(**kwargs: Any) -> str:
        cancelled = await client.delete(
            f"/v1/attendance/face-profiles/{employee_id}/enrollment-window", headers=admin
        )
        assert cancelled.status_code < 300, cancelled.text
        return await enroll(**kwargs)

    monkeypatch.setattr(shadow, "enroll", cancel_then_enroll)
    response = await _submit(client, me)

    assert response.status_code == 409, response.text
    assert await _shadow_rows(company_id) == []
    assert "delete_person" in shadow.names()
    assert "delete_person" in fake_face_provider.names()
    assert fake_photo_storage.objects == {}


async def test_revoke_and_reenroll_replace_the_shadow_person(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    admin, company_id = face_tenant
    _, employee_id = await _enrolled_self(client, face_tenant)
    (first,) = await _shadow_rows(company_id)

    revoked = await client.delete(f"/v1/attendance/face-profiles/{employee_id}", headers=admin)
    assert revoked.status_code == 200, revoked.text
    assert await _shadow_rows(company_id) == []
    assert first["provider_person_id"] in await _queued(company_id, "REVOKED")

    await enroll_and_approve(client, admin, company_id, employee_id)
    (second,) = await _shadow_rows(company_id)
    assert second["provider_person_id"] != first["provider_person_id"]


async def test_reject_removes_the_shadow_person(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider, shadow: SlowFake
) -> None:
    admin, company_id = face_tenant
    me, employee_id = await _enrolled_self(client, face_tenant, enroll=False)
    assert (await _open(client, admin, employee_id)).status_code == 201
    assert (await _submit(client, me)).status_code == 201
    (row,) = await _shadow_rows(company_id)

    rejected = await client.post(
        f"/v1/attendance/face-profiles/{employee_id}/reject", headers=admin, json={}
    )

    assert rejected.status_code == 200, rejected.text
    assert await _shadow_rows(company_id) == []
    assert row["provider_person_id"] in await _queued(company_id, "REJECTED")


# -- results: the platform super admin only ----------------------------------------------------

BASE = "/v1/platform/face-comparisons"


@pytest.fixture
async def super_admin(client: AsyncClient) -> AsyncIterator[dict[str, str]]:
    ctx, admin_id = await _make_platform_admin(client, "SUPER_ADMIN")
    yield ctx.headers
    await _delete_platform_admin(admin_id)


@pytest.fixture
async def plain_admin(client: AsyncClient) -> AsyncIterator[dict[str, str]]:
    ctx, admin_id = await _make_platform_admin(client, "ADMIN")
    yield ctx.headers
    await _delete_platform_admin(admin_id)


async def test_report_filters_and_ground_truth_metrics(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    shadow: SlowFake,
    super_admin: dict[str, str],
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    assert (await face_punch(client, headers, "IN")).status_code == 201
    shadow.match = FaceMatchResult("NO_MATCH", Decimal("0.2000"))
    assert (await face_punch(client, headers, "OUT")).status_code == 201

    company = {"company_id": str(company_id)}
    listed = await client.get(BASE, headers=super_admin, params=company)
    assert listed.status_code == 200, listed.text
    assert listed.json()["pagination"]["total"] == 2
    assert "provider_person_id" not in listed.text
    rows = listed.json()["data"]
    assert rows[0]["employee_name"].startswith("Asha") and rows[0]["employee_code"]
    disagree = await client.get(
        BASE, headers=super_admin, params={**company, "agreement": "disagree"}
    )
    assert disagree.json()["pagination"]["total"] == 1

    for row in rows:
        labelled = await client.patch(
            f"{BASE}/{row['id']}/ground-truth",
            headers=super_admin,
            params=company,
            json={"ground_truth": "GENUINE"},
        )
        assert labelled.status_code == 200, labelled.text

    response = await client.get(f"{BASE}/summary", headers=super_admin, params=company)
    summary = response.json()["data"]
    assert summary["total"] == 2 and summary["comparable"] == 2
    assert summary["both_matched"] == 1 and summary["primary_only_matched"] == 1
    assert summary["agreement_pct"] == 50.0
    assert summary["primary"]["latency"]["samples"] == 2
    assert summary["shadow"]["latency"]["p95_ms"] is not None
    # Genuine attempts: the primary accepted both, the shadow wrongly rejected one.
    assert summary["primary"]["labelled"]["frr"] == 0.0
    assert summary["shadow"]["labelled"]["frr"] == 0.5
    assert summary["shadow"]["labelled"]["far"] is None  # no impostor trials yet

    setup = (await client.get(f"{BASE}/setup", headers=super_admin)).json()["data"]
    assert setup == {
        "enabled": True,
        "primary_provider": "facepp",
        "shadow_provider": "opensource",
    }


async def test_one_company_never_shows_anothers_rows(
    client: AsyncClient,
    face_tenant: Tenant,
    face_tenant_b: Tenant,
    fake_face_provider: FakeFaceProvider,
    shadow: SlowFake,
    super_admin: dict[str, str],
) -> None:
    headers, company_id, _ = await _setup(client, face_tenant, shadow)
    assert (await face_punch(client, headers)).status_code == 201
    (row,) = await _comparisons(company_id)
    other = {"company_id": str(face_tenant_b[1])}

    listed = await client.get(BASE, headers=super_admin, params=other)
    assert listed.json()["data"] == []
    labelled = await client.patch(
        f"{BASE}/{row['id']}/ground-truth",
        headers=super_admin,
        params=other,
        json={"ground_truth": "GENUINE"},
    )
    assert labelled.status_code == 404
    assert (await client.get(BASE, headers=super_admin)).status_code == 422  # company is required


async def test_only_a_platform_super_admin_can_read_results(
    client: AsyncClient, face_tenant: Tenant, plain_admin: dict[str, str]
) -> None:
    hr, company_id = face_tenant
    params = {"company_id": str(company_id)}
    for path in (BASE, f"{BASE}/summary", f"{BASE}/setup"):
        assert (await client.get(path, headers=hr, params=params)).status_code == 401
        assert (await client.get(path, headers=plain_admin, params=params)).status_code == 403
        assert (await client.get(path, params=params)).status_code == 401
    # The former tenant routes are gone, for HR as well.
    for path in ("face-verification-comparisons", "face-shadow-enrollments"):
        assert (await client.get(f"/v1/attendance/{path}", headers=hr)).status_code == 404
