"""`GET /v1/attendance/face-scans`: HR sees why a face punch was refused, within their scope."""

from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from httpx import AsyncClient
from tests.integration.modules.attendance.conftest import (
    LIVE_PROBS,
    SPOOF_PROBS,
    FakeFaceProvider,
    FakeLivenessEngine,
    FakePhotoStorage,
)
from tests.integration.modules.attendance.test_attendance_security import (
    _create_permission_scoped_user,
)
from tests.integration.modules.attendance.test_face_punch import _enrolled_self, face_punch

from hrms.modules.attendance.face_scans import scan_photos
from hrms.modules.attendance.face_verification import FaceMatchResult, FaceProviderError
from hrms.modules.attendance.permissions import (
    ATTENDANCE_FACE_ENROLLMENT_MANAGE,
    ATTENDANCE_VIEW,
)

pytestmark = pytest.mark.asyncio

Tenant = tuple[dict[str, str], UUID]
PATH = "/v1/attendance/face-scans"


@pytest.fixture(autouse=True)
def _photo_storage(fake_photo_storage: FakePhotoStorage) -> None:
    """Enrollment stores a review photo; keep it in memory for every test here."""


async def test_shows_which_photo_failed_and_hides_vendor_ids(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
) -> None:
    admin, _ = face_tenant
    me, employee_id = await _enrolled_self(client, face_tenant)
    # The second photo checked is the weak one, so the third is never sent for matching.
    fake_face_provider.verify_results = [
        FaceMatchResult("MATCHED", Decimal("0.9500"), "req-secret-1"),
        FaceMatchResult("NO_MATCH", Decimal("0.8600"), "req-secret-2"),
    ]
    assert (await face_punch(client, me)).status_code == 422

    response = await client.get(PATH, headers=admin)

    assert response.status_code == 200, response.text
    assert "req-secret" not in response.text
    assert "provider_person_id" not in response.text
    (scan,) = response.json()["data"]
    assert scan["employee_id"] == employee_id
    assert scan["employee_name"]
    assert scan["direction"] == "IN"
    assert scan["result"] == "IDENTITY_INCONSISTENT"
    assert scan["service_problem"] is False
    assert scan["punch_id"] is None
    assert Decimal(scan["similarity"]) == Decimal("0.86")
    assert [p["number"] for p in scan["photos"]] == [1, 2, 3]
    assert {p["live_result"] for p in scan["photos"]} == {"LIVE"}
    assert [p["match_result"] for p in scan["photos"]] == ["MATCHED", "NO_MATCH", None]
    assert Decimal(scan["photos"][1]["similarity"]) == Decimal("0.86")


async def test_spoof_and_service_failures_are_told_apart(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
) -> None:
    admin, _ = face_tenant
    me, _ = await _enrolled_self(client, face_tenant)
    fake_liveness_engine.probs = [LIVE_PROBS, SPOOF_PROBS, LIVE_PROBS]
    assert (await face_punch(client, me)).status_code == 422
    fake_liveness_engine.probs = [LIVE_PROBS] * 3
    fake_face_provider.fail_with["verify"] = FaceProviderError("down", outage=True)
    # 502, not the 503 that offers a check-in without a face: a suspected spoof just before it.
    assert (await face_punch(client, me)).status_code == 502

    service, spoof = (await client.get(PATH, headers=admin)).json()["data"]

    assert spoof["result"] == "SPOOF_SUSPECTED"
    assert spoof["photos"][1]["live_result"] == "SPOOF_SUSPECTED"
    assert spoof["photos"][1]["match_result"] is None
    assert (spoof["service_problem"], spoof["provider_down"]) == (False, False)
    assert service["result"] == "PROVIDER_ERROR"
    assert (service["service_problem"], service["provider_down"]) == (True, True)


async def test_passed_scans_only_on_request_and_filters(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
) -> None:
    admin, _ = face_tenant
    me, employee_id = await _enrolled_self(client, face_tenant)
    _, other_id = await _enrolled_self(client, face_tenant, enroll=False)
    fake_face_provider.match = FaceMatchResult("NO_MATCH", Decimal("0.4000"))
    assert (await face_punch(client, me)).status_code == 422
    fake_face_provider.match = FaceMatchResult("MATCHED", Decimal("0.9700"))
    punched = await face_punch(client, me)
    assert punched.status_code == 201, punched.text

    async def results(**params: str) -> list[str]:
        response = await client.get(PATH, headers=admin, params=params)
        assert response.status_code == 200, response.text
        assert response.json()["pagination"]["total"] == len(response.json()["data"])
        return [s["result"] for s in response.json()["data"]]

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    assert await results() == ["NO_MATCH"]
    assert await results(outcome="ALL") == ["MATCHED", "NO_MATCH"]
    assert await results(employee_id=employee_id) == ["NO_MATCH"]
    assert await results(employee_id=other_id) == []
    # A day of slack each side: the test may straddle midnight.
    assert await results(date_from=str(today - timedelta(days=1)), date_to=str(today)) == [
        "NO_MATCH"
    ]
    assert await results(date_from=str(today + timedelta(days=1))) == []
    assert await results(date_to=str(today - timedelta(days=2))) == []
    bad = await client.get(PATH, headers=admin, params={"outcome": "nope"})
    assert bad.status_code == 422


async def test_permission_scope_and_tenant_isolation(
    client: AsyncClient,
    face_tenant: Tenant,
    face_tenant_b: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
) -> None:
    _, company_id = face_tenant
    me, _ = await _enrolled_self(client, face_tenant)
    _, other_id = await _enrolled_self(client, face_tenant, enroll=False)
    fake_face_provider.match = FaceMatchResult("NO_MATCH", Decimal("0.4000"))
    assert (await face_punch(client, me)).status_code == 422

    # An employee cannot read scans, not even their own: scores are for HR.
    assert (await client.get(PATH, headers=me)).status_code == 403
    viewer, _ = await _create_permission_scoped_user(
        company_id=company_id, permission_codes=[ATTENDANCE_VIEW], data_scope="COMPANY"
    )
    assert (await client.get(PATH, headers=viewer)).status_code == 403
    # Someone whose reach is only themself does not see the other employee's scan.
    narrow, _ = await _create_permission_scoped_user(
        company_id=company_id,
        permission_codes=[ATTENDANCE_FACE_ENROLLMENT_MANAGE],
        data_scope="SELF",
        caller_employee_id=UUID(other_id),
    )
    narrowed = await client.get(PATH, headers=narrow)
    assert narrowed.status_code == 200, narrowed.text
    assert narrowed.json()["data"] == []
    # Another company sees nothing.
    other_company = await client.get(PATH, headers=face_tenant_b[0])
    assert other_company.json()["data"] == []


@pytest.mark.parametrize(
    "detail",
    [
        None,
        {},
        [],
        {"liveness": {"error": "INVALID_IMAGE"}},
        {"challenge": "FACE_LIVENESS_CHALLENGE_USED"},
        {"liveness": {"frames": "x"}, "identity": []},
    ],
)
async def test_scans_without_photo_detail_have_no_photos(detail: object) -> None:
    assert scan_photos(detail) == []
