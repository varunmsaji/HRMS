"""Face scans for HR: every attempt to punch with a face, and why the refused ones were refused.

Reads `face_verification_attempt`, which the punch flow already writes; it changes nothing. HR sees
results and scores only. The vendor's person id and request ids stay out of the answer, and no
photo of a punch is ever stored. `photos` is empty when the attempt never got as far as checking
them, or once the retention cleanup has erased the detail (`face_cleanup.py`).
"""

from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from hrms.modules.attendance.models import FaceLivenessSession, FaceVerificationAttempt
from hrms.modules.attendance.muster_export import display_name
from hrms.modules.attendance.repository import (
    FACE_OUTAGE_KEY,
    INFRASTRUCTURE_FAILURE_DECISIONS,
)
from hrms.modules.employee.models import Employee
from hrms.shared.pagination import PageParams
from hrms.shared.timezone import resolve_zoneinfo

FaceScanOutcome = Literal["FAILED", "ALL"]


class FaceScanPhotoRead(BaseModel):
    """One photo of a scan. A null result means that check did not run on this photo: the scan
    stops at the first photo that fails."""

    #: 1-based, in the order the photos were sent.
    number: int
    #: LIVE, SPOOF_SUSPECTED or INCONCLUSIVE.
    live_result: str | None = None
    #: With INCONCLUSIVE: NO_FACE, MULTIPLE_FACES, FACE_TOO_SMALL or LOW_CONFIDENCE.
    live_problem: str | None = None
    live_score: Decimal | None = None
    #: MATCHED, NO_MATCH, NO_FACE or MULTIPLE_FACES.
    match_result: str | None = None
    similarity: Decimal | None = None


class FaceScanRead(BaseModel):
    id: UUID
    employee_id: UUID
    employee_name: str
    scanned_at: str
    #: Null when the scan's one-time check is unknown or has been cleaned up.
    direction: str | None
    #: `face_verification_attempt.decision`: MATCHED, or why the scan was refused.
    result: str
    #: The face service or our own check failed. Not the employee's doing, and never counted
    #: towards the failed-scan limit.
    service_problem: bool
    #: With PROVIDER_ERROR: the outside face service itself was down.
    provider_down: bool
    #: The lowest accepted match of a passed scan, or the match that refused a failed one.
    similarity: Decimal | None
    live_score: Decimal | None
    #: The punch a passed scan recorded.
    punch_id: UUID | None
    photos: list[FaceScanPhotoRead]


def _items(detail: Any, section: str) -> list[dict[str, Any]]:
    part = detail.get(section) if isinstance(detail, dict) else None
    frames = part.get("frames") if isinstance(part, dict) else None
    return [f for f in frames if isinstance(f, dict)] if isinstance(frames, list) else []


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) else None


def _score(value: Any) -> Decimal | None:
    if not isinstance(value, str):
        return None
    try:
        score = Decimal(value)
    except InvalidOperation:
        return None
    return score if score.is_finite() else None


def scan_photos(detail: Any) -> list[FaceScanPhotoRead]:
    """Per-photo results out of the stored evidence. Only named fields are copied, so nothing else
    kept there (provider request ids) can reach a client. Older rows with another shape simply have
    no photo detail."""
    matches = {f["index"]: f for f in _items(detail, "identity") if isinstance(f.get("index"), int)}
    return [
        FaceScanPhotoRead(
            number=index + 1,
            live_result=_text(frame.get("decision")),
            live_problem=_text(frame.get("reason")),
            live_score=_score(frame.get("live")),
            match_result=_text(matches.get(index, {}).get("decision")),
            similarity=_score(matches.get(index, {}).get("similarity")),
        )
        for index, frame in enumerate(_items(detail, "liveness"))
    ]


class FaceScanService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_scans(
        self,
        company_id: UUID,
        *,
        page: PageParams,
        visible_employee_ids: frozenset[UUID] | None,
        employee_id: UUID | None,
        date_from: date | None,
        date_to: date | None,
        outcome: FaceScanOutcome,
        tz_name: str,
    ) -> tuple[list[FaceScanRead], int]:
        """Newest first. Dates are company-local. `visible_employee_ids=None` is COMPANY scope."""
        if visible_employee_ids is not None and not visible_employee_ids:
            return [], 0
        attempt = FaceVerificationAttempt
        zone = resolve_zoneinfo(tz_name)
        where = [attempt.company_id == company_id]
        if visible_employee_ids is not None:
            where.append(attempt.employee_id.in_(visible_employee_ids))
        if employee_id is not None:
            where.append(attempt.employee_id == employee_id)
        if outcome == "FAILED":
            where.append(attempt.decision != "MATCHED")
        if date_from is not None:
            where.append(attempt.created_at >= datetime.combine(date_from, time.min, tzinfo=zone))
        if date_to is not None:
            end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=zone)
            where.append(attempt.created_at < end)

        total = int(
            (
                await self._session.execute(select(func.count()).select_from(attempt).where(*where))
            ).scalar_one()
        )
        rows = await self._session.execute(
            select(
                attempt,
                FaceLivenessSession.direction,
                Employee.first_name,
                Employee.middle_name,
                Employee.last_name,
                Employee.display_name,
            )
            .join(Employee, Employee.id == attempt.employee_id)
            .outerjoin(FaceLivenessSession, FaceLivenessSession.id == attempt.liveness_session_id)
            .where(*where)
            .order_by(attempt.created_at.desc(), attempt.id)
            .limit(page.limit)
            .offset(page.offset)
        )
        return [
            FaceScanRead(
                id=row.id,
                employee_id=row.employee_id,
                employee_name=display_name(first, middle, last, shown),
                scanned_at=row.created_at.isoformat().replace("+00:00", "Z"),
                direction=direction,
                result=row.decision,
                service_problem=row.decision in INFRASTRUCTURE_FAILURE_DECISIONS,
                provider_down=FACE_OUTAGE_KEY in (row.provider_response or {}),
                similarity=row.similarity,
                live_score=row.liveness_score,
                punch_id=row.punch_id,
                photos=scan_photos(row.provider_response),
            )
            for row, direction, first, middle, last, shown in rows
        ], total
