"""The adaptive face-punch rules (`Settings.face_punch_adaptive_enabled`, Face++ only, off by
default). Off, a punch follows the original rule: every frame LIVE and every frame matched at
`face_match_min_similarity`.

On, three things change, and anything doubtful falls back to checking every usable frame:

1. One frame in which no usable face was found is dropped, if at least two LIVE frames remain.
   A frame that looks like a spoof, shows several faces or scores between live and spoof still
   rejects the whole capture.
2. If our own face model says all usable frames show ONE person, Face++ gets the best frame, and a
   second only when the first is borderline. That model never approves or rejects anybody: it only
   decides whether fewer frames are enough. If it disagrees, cannot read a frame, fails or times
   out, every usable frame goes to Face++ under the original pass mark.
3. The pass mark becomes Face++'s own strictest one (its "1e-5" threshold, returned with every
   answer), never below `facepp_punch_min_similarity` and never above the original pass mark. An
   answer without that threshold keeps the original pass mark.

Enrollment does not use this module. The floor and the same-person threshold are uncalibrated."""

import asyncio
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Literal, Protocol

from hrms.core.config.settings import Settings
from hrms.core.observability.logging import get_logger, safe_error, safe_log
from hrms.modules.attendance.face_verification import PROVIDER_FACEPP, FaceMatchResult
from hrms.modules.attendance.liveness import LivenessAssessment
from hrms.modules.attendance.opensource_face.embedding_service import EmbeddingOutcome
from hrms.modules.attendance.opensource_face.similarity import cosine

_logger = get_logger(__name__)

#: Unscored outcomes that say nothing about an attack: the camera just missed the face.
_DROPPABLE_REASONS = frozenset({"NO_FACE", "FACE_TOO_SMALL"})
_MAX_DROPPED_FRAMES = 1
_MIN_USABLE_FRAMES = 2

FrameVerdict = Literal["ACCEPT", "NEEDS_SECOND", "REJECT"]


class FaceEmbedder(Protocol):
    async def embed(self, image: bytes) -> EmbeddingOutcome: ...


def adaptive_applies(settings: Settings, provider_name: str) -> bool:
    return settings.face_punch_adaptive_enabled and provider_name == PROVIDER_FACEPP


def usable_frames(assessment: LivenessAssessment) -> list[int] | None:
    """Indexes of the LIVE frames when the capture may go on to identity matching, best P(real)
    first (ties: earliest first); None when it must be rejected."""
    live = [i for i, f in enumerate(assessment.frames) if f.decision == "LIVE"]
    others = [f for f in assessment.frames if f.decision != "LIVE"]
    if any(f.decision != "INCONCLUSIVE" or f.reason not in _DROPPABLE_REASONS for f in others):
        return None
    if len(others) > _MAX_DROPPED_FRAMES or len(live) < min(
        _MIN_USABLE_FRAMES, len(assessment.frames)
    ):
        return None
    return sorted(live, key=lambda i: (-(assessment.frames[i].live_score or Decimal(0)), i))


def weakest_live_score(assessment: LivenessAssessment, indexes: Sequence[int]) -> Decimal | None:
    scores = [assessment.frames[i].live_score for i in indexes]
    known = [s for s in scores if s is not None]
    return min(known) if known and len(known) == len(scores) else None


async def frames_show_one_person(
    embedder: FaceEmbedder | None, frames: Sequence[bytes], settings: Settings
) -> bool:
    """True only when our own model read a face in every frame and every pair agrees. Any failure
    is False, which costs extra Face++ calls and nothing else. The outcome is logged (a reason and
    the lowest similarity, never an embedding) so a trial can judge the threshold."""

    def outcome_is(result: str, lowest: float | None = None) -> bool:
        safe_log(
            _logger.info,
            "face_same_person_check",
            result=result,
            frames=len(frames),
            lowest_similarity=None if lowest is None else round(lowest, 4),
        )
        return result == "ONE_PERSON"

    if embedder is None:
        return outcome_is("NO_MODEL")
    if len(frames) < _MIN_USABLE_FRAMES:
        return outcome_is("TOO_FEW_FRAMES")
    try:
        async with asyncio.timeout(settings.face_os_inference_timeout_seconds):
            embeddings: list[tuple[float, ...]] = []
            for frame in frames:
                outcome = await embedder.embed(frame)
                if outcome.status != "OK" or outcome.embedding is None:
                    return outcome_is(f"FRAME_{outcome.status}")
                embeddings.append(outcome.embedding)
        lowest = min(cosine(a, b) for i, a in enumerate(embeddings) for b in embeddings[i + 1 :])
    except Exception as exc:  # noqa: BLE001 - the fallback is the stricter original rule
        safe_log(_logger.warning, "face_same_person_check_failed", **safe_error(exc))
        return False
    agrees = lowest >= settings.face_punch_same_person_min_similarity
    return outcome_is("ONE_PERSON" if agrees else "DIFFERENT", lowest)


@dataclass(frozen=True)
class PassMark:
    strict: Decimal
    floor: Decimal

    def relaxed(self, match: FaceMatchResult) -> Decimal:
        if match.provider_threshold is None:
            return self.strict
        return min(self.strict, max(self.floor, match.provider_threshold))

    def judge(self, match: FaceMatchResult, *, second: bool) -> FrameVerdict:
        """`match.decision` was made at the strict mark, so NO_MATCH may still clear the relaxed
        one. MULTIPLE_FACES, NO_FACE, an unknown verdict or a missing score never pass."""
        if match.decision not in ("MATCHED", "NO_MATCH") or match.similarity is None:
            return "REJECT"
        if match.decision == "MATCHED" and match.similarity >= self.strict:
            return "ACCEPT"
        if match.similarity < self.relaxed(match):
            return "REJECT"
        return "ACCEPT" if second else "NEEDS_SECOND"
