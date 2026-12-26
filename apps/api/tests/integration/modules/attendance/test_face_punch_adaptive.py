"""Face punches with the adaptive rules on (`face_punch_policy.py`), end to end: real app, DB and
RBAC; fake Face++ provider, liveness engine and embedder. With them off, the original rules are
covered by `test_face_punch.py` and `test_face_integrity_hardening.py`."""

from collections.abc import Iterator
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from entrypoints.api import app
from httpx import AsyncClient
from tests.integration.modules.attendance.conftest import (
    LIVE_PROBS,
    SPOOF_PROBS,
    UNSURE_PROBS,
    FakeFaceProvider,
    FakeLivenessEngine,
    FakePhotoStorage,
)
from tests.integration.modules.attendance.test_face_punch import (
    _attempts,
    _enrolled_self,
    _punch_count,
    face_punch,
)

from hrms.core.config.settings import get_settings
from hrms.modules.attendance.dependencies import get_face_embedder
from hrms.modules.attendance.face_verification import FaceMatchResult, FaceProviderError
from hrms.modules.attendance.opensource_face.embedding_service import EmbeddingOutcome

pytestmark = pytest.mark.asyncio

Tenant = tuple[dict[str, str], UUID]
ME = EmbeddingOutcome("OK", (1.0, 0.0))
SOMEONE_ELSE = EmbeddingOutcome("OK", (0.0, 1.0))


class FakeEmbedder:
    def __init__(self) -> None:
        self.outcomes: list[Any] = []
        self.seen: list[bytes] = []

    async def embed(self, image: bytes) -> EmbeddingOutcome:
        self.seen.append(image)
        outcome = self.outcomes.pop(0) if self.outcomes else ME
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture(autouse=True)
def embedder(
    monkeypatch: pytest.MonkeyPatch,
    fake_photo_storage: FakePhotoStorage,
    fake_face_provider: FakeFaceProvider,
) -> Iterator[FakeEmbedder]:
    monkeypatch.setattr(get_settings(), "face_punch_adaptive_enabled", True)
    fake = FakeEmbedder()
    app.dependency_overrides[get_face_embedder] = lambda: fake
    yield fake
    app.dependency_overrides.pop(get_face_embedder, None)


def facepp(similarity: str, threshold: str | None = "0.765") -> FaceMatchResult:
    """What the adapter returns: its verdict is made at the original 0.90 mark."""
    value = Decimal(similarity)
    return FaceMatchResult(
        "MATCHED" if value >= Decimal("0.90") else "NO_MATCH",
        value,
        f"r-{similarity}",
        Decimal(threshold) if threshold else None,
    )


async def _punch(
    client: AsyncClient, tenant: Tenant, provider: FakeFaceProvider, *results: FaceMatchResult
) -> tuple[Any, dict[str, Any], int, int]:
    """(response, attempt row, Face++ calls, saved punches)."""
    headers, _ = await _enrolled_self(client, tenant)
    provider.calls.clear()
    provider.verify_results = list(results)
    response = await face_punch(client, headers)
    calls = provider.names().count("verify")
    (attempt,) = await _attempts(tenant[1])
    return response, attempt, calls, await _punch_count(client, headers)


@pytest.mark.parametrize(
    ("results", "status", "calls", "similarity"),
    [
        (["0.91"], 201, 1, "0.9100"),
        (["0.84", "0.83"], 201, 2, "0.8300"),
        (["0.84", "0.95"], 201, 2, "0.8400"),
        (["0.84", "0.79"], 422, 2, None),
        (["0.79"], 422, 1, None),
    ],
)
async def test_one_photo_or_two_when_borderline(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    results: list[str],
    status: int,
    calls: int,
    similarity: str | None,
) -> None:
    response, attempt, made, punches = await _punch(
        client, face_tenant, fake_face_provider, *map(facepp, results)
    )
    assert response.status_code == status, response.text
    assert (made, punches) == (calls, 1 if status == 201 else 0)
    identity = attempt["provider_response"]["identity"]
    assert identity["policy"] == "ONE_PERSON"
    assert [Decimal(f["pass_mark"]) for f in identity["frames"]] == [Decimal("0.80")] * calls
    if similarity is None:
        assert response.json()["error"]["code"] == "FACE_NOT_MATCHED"
        assert attempt["punch_id"] is None
    else:
        assert attempt["similarity"] == Decimal(similarity)


@pytest.mark.parametrize("threshold", [None, "0.86"])
async def test_missing_or_stricter_facepp_threshold_raises_the_mark(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    threshold: str | None,
) -> None:
    response, _, calls, punches = await _punch(
        client, face_tenant, fake_face_provider, facepp("0.85", threshold)
    )
    assert (response.status_code, calls, punches) == (422, 1, 0)


@pytest.mark.parametrize("reason", ["NO_FACE", "FACE_TOO_SMALL"])
async def test_one_unclear_photo_is_dropped_and_never_used(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
    embedder: FakeEmbedder,
    reason: Any,
) -> None:
    headers, _ = await _enrolled_self(client, face_tenant)
    fake_liveness_engine.unscored_frames = {0: reason}
    fake_face_provider.calls.clear()
    fake_face_provider.verify_results = [facepp("0.84"), facepp("0.84")]

    response = await face_punch(client, headers)

    assert response.status_code == 201, response.text
    dropped = fake_liveness_engine.calls[-1][0]
    sent = [c[1]["image"] for c in fake_face_provider.calls]
    assert len(sent) == 2 and dropped not in sent
    assert len(embedder.seen) == 2 and dropped not in embedder.seen
    assert Decimal(response.json()["data"]["liveness_score"]) == Decimal("0.9500")


@pytest.mark.parametrize(
    ("probs", "unscored"),
    [
        ([LIVE_PROBS], {0: "NO_FACE", 1: "NO_FACE"}),
        ([LIVE_PROBS], {1: "MULTIPLE_FACES"}),
        ([LIVE_PROBS, SPOOF_PROBS, LIVE_PROBS], {}),
        ([LIVE_PROBS, SPOOF_PROBS, LIVE_PROBS], {0: "NO_FACE"}),
        ([LIVE_PROBS, UNSURE_PROBS, LIVE_PROBS], {}),
    ],
)
async def test_anything_worse_than_one_unclear_photo_still_rejects(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    fake_liveness_engine: FakeLivenessEngine,
    probs: list[list[float]],
    unscored: Any,
) -> None:
    fake_liveness_engine.probs, fake_liveness_engine.unscored_frames = probs, unscored
    response, _, calls, punches = await _punch(client, face_tenant, fake_face_provider)
    assert (response.status_code, calls, punches) == (422, 0, 0)


@pytest.mark.parametrize(
    "doubt",
    [
        [ME, SOMEONE_ELSE, ME],
        [ME, EmbeddingOutcome("NO_FACE")],
        [RuntimeError("model broke")],
    ],
)
async def test_any_doubt_checks_every_photo_at_the_original_mark(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    embedder: FakeEmbedder,
    doubt: list[Any],
) -> None:
    embedder.outcomes = doubt
    response, attempt, calls, punches = await _punch(
        client, face_tenant, fake_face_provider, facepp("0.95"), facepp("0.95"), facepp("0.89")
    )
    assert (response.status_code, calls, punches) == (422, 3, 0)
    assert attempt["decision"] == "IDENTITY_INCONSISTENT"
    assert attempt["provider_response"]["identity"]["policy"] == "EVERY_FRAME"


async def test_doubt_still_passes_when_every_photo_matches(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    embedder: FakeEmbedder,
) -> None:
    embedder.outcomes = [ME, SOMEONE_ELSE]
    response, _, calls, punches = await _punch(
        client, face_tenant, fake_face_provider, *[facepp("0.95")] * 3
    )
    assert (response.status_code, calls, punches) == (201, 3, 1)


async def test_the_local_model_agreeing_never_approves_anyone(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider
) -> None:
    """All photos show one person, who is not this employee."""
    response, _, calls, punches = await _punch(
        client, face_tenant, fake_face_provider, facepp("0.21")
    )
    assert (response.status_code, calls, punches) == (422, 1, 0)


async def test_facepp_failing_on_the_second_photo_is_not_a_pass(
    client: AsyncClient, face_tenant: Tenant, fake_face_provider: FakeFaceProvider
) -> None:
    headers, _ = await _enrolled_self(client, face_tenant)
    fake_face_provider.verify_results = [facepp("0.84")]
    original = fake_face_provider.verify

    async def verify(**kwargs: Any) -> FaceMatchResult:
        if not fake_face_provider.verify_results:
            raise FaceProviderError("down")
        return await original(**kwargs)

    fake_face_provider.verify = verify  # type: ignore[method-assign]
    response = await face_punch(client, headers)
    assert response.status_code == 502, response.text
    assert await _punch_count(client, headers) == 0


async def test_other_providers_keep_the_original_rules(
    client: AsyncClient,
    face_tenant: Tenant,
    fake_face_provider: FakeFaceProvider,
    embedder: FakeEmbedder,
) -> None:
    fake_face_provider.provider_name = "AZURE"
    _, attempt, calls, punches = await _punch(
        client, face_tenant, fake_face_provider, *[facepp("0.95")] * 3
    )
    assert (calls, punches, embedder.seen) == (3, 1, [])
    assert "policy" not in attempt["provider_response"]["identity"]
