"""Enrolling an employee with the comparison (shadow) engine as part of their normal enrollment.

While shadow comparison is on (`face_comparison.py`), the three photos an employee submits for the
official provider are also enrolled with the shadow one, so their punches can be compared without
a second capture. Rules:

* it never decides anything: an ordinary failure here is logged and swallowed, and the official
  enrollment completes exactly as it would without it (the punches then record NOT_ENROLLED);
* only engines that run on our own infrastructure are enrolled this way. The employee agreed to
  their face being used to verify attendance; that is not taken as agreement to send it to an
  additional outside company for a comparison, so a Face++ or Azure shadow is never auto-enrolled;
* the shadow row lives and dies with the official profile: written in the same transaction,
  removed (with a queued provider-side deletion) on rejection, revocation or re-enrollment.
"""

import asyncio
from collections.abc import Awaitable, Callable, Mapping
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.core.config.settings import Settings
from hrms.core.observability.logging import get_logger, safe_error, safe_log
from hrms.modules.attendance.face_verification import (
    FaceProviderMultipleFacesError,
    FaceProviderNoFaceError,
    FaceVerificationProvider,
)
from hrms.modules.attendance.models import FaceShadowEnrollment
from hrms.modules.attendance.repository import FaceExternalDeletionRepository

_logger = get_logger(__name__)

SELF_HOSTED_PROVIDERS = frozenset({"OPENSOURCE", "COMPREFACE"})
_MAX_SECONDS = 30.0


def enrollable_shadow(
    shadow: FaceVerificationProvider | None, primary: FaceVerificationProvider
) -> FaceVerificationProvider | None:
    if shadow is None or shadow.provider_name == primary.provider_name:
        return None
    return shadow if shadow.provider_name in SELF_HOSTED_PROVIDERS else None


def _budget_seconds(settings: Settings) -> float:
    """Half of what the reservation lease leaves after the official provider's own budget, so the
    submission still finalizes well inside its lease."""
    spare = (
        settings.face_enrollment_lease_seconds - settings.face_enrollment_provider_budget_seconds
    )
    return min(_MAX_SECONDS, spare / 2)


async def enroll_with_shadow(
    provider: FaceVerificationProvider,
    settings: Settings,
    *,
    employee_id: UUID,
    images: Mapping[str, bytes],
    content_types: Mapping[str, str],
    guard: Callable[[str], Awaitable[None]],
    discard: Callable[[str], Awaitable[None]],
) -> str | None:
    """The shadow person id, or None when it could not be made. `guard` records the new person for
    clean-up in case this process dies; `discard` removes one that will not be used. The front
    photo is required; another angle the engine cannot read is skipped. Cancellation propagates,
    after the half-made person is discarded."""
    person_id: str | None = None
    try:
        async with asyncio.timeout(_budget_seconds(settings)):
            person_id = await provider.enroll(
                label=str(employee_id), image=images["front"], content_type=content_types["front"]
            )
            await guard(person_id)
            for angle, image in images.items():
                if angle == "front":
                    continue
                try:
                    await provider.add_reference_photo(
                        person_id=person_id, image=image, content_type=content_types[angle]
                    )
                except (FaceProviderNoFaceError, FaceProviderMultipleFacesError) as exc:
                    safe_log(
                        _logger.info,
                        "face_shadow_enrollment_angle_skipped",
                        provider=provider.provider_name,
                        angle=angle,
                        **safe_error(exc),
                    )
    except Exception as exc:  # noqa: BLE001 - the comparison must never fail an enrollment
        safe_log(
            _logger.warning,
            "face_shadow_enrollment_failed",
            provider=provider.provider_name,
            employee_id=str(employee_id),
            **safe_error(exc),
        )
        await discard_quietly(person_id, discard)
        return None
    except BaseException:
        await asyncio.shield(discard_quietly(person_id, discard))
        raise
    return person_id


async def discard_quietly(person_id: str | None, discard: Callable[[str], Awaitable[None]]) -> None:
    if person_id is None:
        return
    try:
        await discard(person_id)
    except Exception as exc:  # noqa: BLE001 - the queued guard row still removes it later
        safe_log(_logger.warning, "face_shadow_discard_failed", **safe_error(exc))


async def remove_shadow_enrollments(
    session: AsyncSession, *, company_id: UUID, employee_id: UUID, reason: str
) -> None:
    """Drops every shadow enrollment of this employee and queues the provider-side deletions, in
    the caller's transaction. Runs whether or not comparison is currently switched on."""
    rows = (
        (
            await session.execute(
                select(FaceShadowEnrollment)
                .where(
                    FaceShadowEnrollment.company_id == company_id,
                    FaceShadowEnrollment.employee_id == employee_id,
                )
                .with_for_update()
            )
        )
        .scalars()
        .all()
    )
    deletions = FaceExternalDeletionRepository()
    for row in rows:
        await deletions.enqueue(
            session,
            company_id=company_id,
            kind="PROVIDER_PERSON",
            provider=row.provider,
            resource_ref=row.provider_person_id,
            reason=reason,
        )
        await session.delete(row)
    await session.flush()


async def record_shadow_enrollment(
    session: AsyncSession,
    *,
    company_id: UUID,
    employee_id: UUID,
    provider: str,
    person_id: str,
    consent_recorded_at: datetime,
    actor_user_id: UUID | None,
) -> None:
    session.add(
        FaceShadowEnrollment(
            id=uuid4(),
            company_id=company_id,
            employee_id=employee_id,
            provider=provider,
            provider_person_id=person_id,
            consent_recorded_at=consent_recorded_at,
            enrolled_by_user_id=actor_user_id,
        )
    )
    await session.flush()
