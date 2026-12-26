"""The adaptive face-punch rules as pure decisions (`face_punch_policy.py`)."""

import asyncio
from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from hrms.core.config.settings import Settings
from hrms.modules.attendance.face_punch_policy import (
    PassMark,
    adaptive_applies,
    frames_show_one_person,
    usable_frames,
    weakest_live_score,
)
from hrms.modules.attendance.face_verification import FaceMatchResult, get_face_embedder_for
from hrms.modules.attendance.liveness import aggregate, classify_frame, unscored_frame
from hrms.modules.attendance.opensource_face.embedding_service import EmbeddingOutcome

LIVE = [0.02, 0.95, 0.03]
LIVE_BEST = [0.005, 0.99, 0.005]
SPOOF = [0.10, 0.07, 0.83]
UNSURE = [0.30, 0.60, 0.10]


def _capture(*frames: Any) -> Any:
    return aggregate(
        [
            unscored_frame(f)
            if isinstance(f, str)
            else classify_frame(f, live_threshold=0.9, spoof_threshold=0.5)
            for f in frames
        ],
        model_version="t",
    )


def _settings(**overrides: Any) -> Settings:
    return Settings(
        environment="development",
        **{
            "face_punch_adaptive_enabled": True,
            "face_os_enabled": True,
            "face_os_model_dir": "/not-used",
            **overrides,
        },
    )


@pytest.mark.parametrize(
    ("frames", "expected"),
    [
        ((LIVE, LIVE, LIVE), [0, 1, 2]),
        ((LIVE, LIVE, LIVE_BEST), [2, 0, 1]),
        ((LIVE, "NO_FACE", LIVE_BEST), [2, 0]),
        (("FACE_TOO_SMALL", LIVE, LIVE), [1, 2]),
        ((LIVE, "NO_FACE", "NO_FACE"), None),
        ((LIVE, "NO_FACE", "FACE_TOO_SMALL"), None),
        ((LIVE, SPOOF, LIVE), None),
        ((LIVE, UNSURE, LIVE), None),
        ((LIVE, "MULTIPLE_FACES", LIVE), None),
        ((LIVE, "NO_FACE", SPOOF), None),
        (("NO_FACE", "NO_FACE", "NO_FACE"), None),
        # Four or five frames: still only one may be dropped.
        ((LIVE, LIVE, LIVE, "NO_FACE"), [0, 1, 2]),
        ((LIVE, LIVE, LIVE, "NO_FACE", "NO_FACE"), None),
        # Fewer frames than usual never means fewer LIVE ones than asked for.
        ((LIVE, "NO_FACE"), None),
        ((LIVE,), [0]),
        (("NO_FACE",), None),
    ],
)
def test_which_captures_may_continue(frames: tuple[Any, ...], expected: list[int] | None) -> None:
    assert usable_frames(_capture(*frames)) == expected


def test_live_score_is_the_weakest_of_the_frames_used() -> None:
    capture = _capture(LIVE, "NO_FACE", LIVE_BEST)
    assert weakest_live_score(capture, [2, 0]) == Decimal("0.9500")
    assert weakest_live_score(capture, [2, 1]) is None
    assert weakest_live_score(capture, []) is None


MARK = PassMark(strict=Decimal("0.90"), floor=Decimal("0.80"))


@pytest.mark.parametrize(
    ("decision", "similarity", "threshold", "first", "second"),
    [
        ("MATCHED", "0.95", "0.765", "ACCEPT", "ACCEPT"),
        ("MATCHED", "0.90", None, "ACCEPT", "ACCEPT"),
        ("NO_MATCH", "0.84", "0.765", "NEEDS_SECOND", "ACCEPT"),
        ("NO_MATCH", "0.80", "0.765", "NEEDS_SECOND", "ACCEPT"),
        ("NO_MATCH", "0.79", "0.765", "REJECT", "REJECT"),
        # Face++'s own mark wins when it is stricter than the floor...
        ("NO_MATCH", "0.84", "0.85", "REJECT", "REJECT"),
        # ...but a pass at the original mark is never made harder.
        ("MATCHED", "0.91", "0.95", "ACCEPT", "ACCEPT"),
        # No threshold in the answer: the original mark.
        ("NO_MATCH", "0.89", None, "REJECT", "REJECT"),
        ("MULTIPLE_FACES", "0.99", "0.765", "REJECT", "REJECT"),
        ("NO_FACE", None, "0.765", "REJECT", "REJECT"),
        ("MATCHED", None, "0.765", "REJECT", "REJECT"),
        ("SOMETHING_NEW", "0.99", "0.765", "REJECT", "REJECT"),
    ],
)
def test_pass_mark(
    decision: Any, similarity: str | None, threshold: str | None, first: str, second: str
) -> None:
    match = FaceMatchResult(
        decision,
        Decimal(similarity) if similarity else None,
        "r",
        Decimal(threshold) if threshold else None,
    )
    assert MARK.judge(match, second=False) == first
    assert MARK.judge(match, second=True) == second


class _Embedder:
    def __init__(self, *outcomes: Any, delay: float = 0.0) -> None:
        self._outcomes = list(outcomes)
        self._delay = delay

    async def embed(self, image: bytes) -> EmbeddingOutcome:
        await asyncio.sleep(self._delay)
        outcome = self._outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


A = EmbeddingOutcome("OK", (1.0, 0.0))
ALMOST_A = EmbeddingOutcome("OK", (0.8, 0.6))
B = EmbeddingOutcome("OK", (0.0, 1.0))


@pytest.mark.parametrize(
    ("outcomes", "expected"),
    [
        ((A, A, ALMOST_A), True),
        ((A, A, B), False),
        ((B, A, A), False),
        # Every pair must agree: A~ALMOST_A and ALMOST_A~B pass, A and B do not.
        ((A, ALMOST_A, B), False),
        ((A, EmbeddingOutcome("NO_FACE"), A), False),
        ((A, EmbeddingOutcome("OK"), A), False),
        ((A, RuntimeError("model broke"), A), False),
        ((A, EmbeddingOutcome("OK", (1.0, 0.0, 0.0)), A), False),
    ],
)
async def test_one_person_only_when_every_frame_agrees(
    outcomes: tuple[Any, ...], expected: bool
) -> None:
    frames = [b"1", b"2", b"3"]
    assert await frames_show_one_person(_Embedder(*outcomes), frames, _settings()) is expected


async def test_one_person_is_false_without_a_model_or_in_time_or_with_one_frame() -> None:
    settings = _settings(face_os_inference_timeout_seconds=0.02)
    assert not await frames_show_one_person(None, [b"1", b"2"], settings)
    assert not await frames_show_one_person(_Embedder(A), [b"1"], settings)
    assert not await frames_show_one_person(_Embedder(A, A, delay=1), [b"1", b"2"], settings)


def test_off_by_default_and_only_for_facepp() -> None:
    assert Settings(environment="development").face_punch_adaptive_enabled is False
    off = _settings(face_punch_adaptive_enabled=False)
    assert not adaptive_applies(off, "FACEPP")
    assert get_face_embedder_for(off) is None
    assert adaptive_applies(_settings(), "FACEPP")
    for other in ("AZURE", "OPENSOURCE", "COMPREFACE"):
        assert not adaptive_applies(_settings(), other)


def test_needs_the_local_model_and_a_sane_floor() -> None:
    for bad in (
        {"face_os_enabled": False},
        {"face_os_model_dir": ""},
        {"facepp_punch_min_similarity": 0.5},
        {"face_punch_same_person_min_similarity": 0.1},
    ):
        with pytest.raises(ValidationError):
            _settings(**bad)
