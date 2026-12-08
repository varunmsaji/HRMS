"""The days behind a pattern alert: the grouped lookup gives exactly what the original scan did.

`PatternAlertService.alerts` used to scan every flagged person's days once per alert; it now groups
the days by person once and reads each alert's own person's days (`matching_dates`). The function
below is the original loop, verbatim (HEAD, before Gate 1), kept here as the oracle: for random
histories, every alert's dates must be identical, in the same order.
"""

import random
from datetime import date, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from hrms.modules.attendance.patterns import (
    MAX_DATES,
    PatternAlertRead,
    alert_sort_key,
    matching_dates,
)

KINDS = ("repeat_late", "frequent_absence", "repeat_missing_punch", "repeat_absent_weekday")


def original_matching(
    days: list[Any],
    employee_id: UUID,
    kind: str,
    day_of_week: int | None,
    window_from: date,
    weekday_from: date,
) -> list[date]:
    """The loop as it was, character for character in its logic."""
    out: list[date] = []
    for r in days:
        if r.employee_id != employee_id:
            continue
        if kind == "repeat_late":
            hit = r.late and r.attendance_date >= window_from
        elif kind == "frequent_absence":
            hit = r.bucket == "ABSENT" and r.attendance_date >= window_from
        elif kind == "repeat_missing_punch":
            hit = r.bucket == "INCOMPLETE" and r.attendance_date >= window_from
        else:
            hit = (
                r.bucket == "ABSENT"
                and r.attendance_date >= weekday_from
                and int(r.weekday) == day_of_week
            )
        if hit:
            out.append(r.attendance_date)
        if len(out) == MAX_DATES:
            break
    return out


def _history(rng: random.Random, employees: list[UUID], last: date) -> list[Any]:
    """Rows as the detail query returns them: newest first, only days that could matter."""
    rows = []
    for emp in employees:
        for back in range(0, 80):
            if rng.random() > 0.4:
                continue
            day = last - timedelta(days=back)
            bucket = rng.choice(["ABSENT", "ABSENT", "INCOMPLETE", "PRESENT"])
            rows.append(
                SimpleNamespace(
                    employee_id=emp,
                    attendance_date=day,
                    bucket=bucket,
                    late=bucket == "PRESENT" and rng.random() < 0.6,
                    weekday=day.weekday(),
                )
            )
    rows.sort(key=lambda r: r.attendance_date, reverse=True)
    return rows


@pytest.mark.parametrize("seed", range(25))
def test_grouped_lookup_equals_the_original_scan_for_random_histories(seed: int) -> None:
    rng = random.Random(seed)
    employees = [uuid4() for _ in range(rng.randint(1, 40))]
    last = date(2026, 11, 29)
    window_from, weekday_from = last - timedelta(days=29), last - timedelta(days=55)
    days = _history(rng, employees, last)
    grouped: dict[UUID, list[Any]] = {}
    for row in days:
        grouped.setdefault(row.employee_id, []).append(row)
    checked = 0
    for emp in employees:
        for kind in KINDS:
            for dow in range(7) if kind == "repeat_absent_weekday" else [None]:
                expected = original_matching(days, emp, kind, dow, window_from, weekday_from)
                got = matching_dates(
                    grouped.get(emp, ()),
                    kind,  # type: ignore[arg-type]
                    dow,
                    window_from=window_from,
                    weekday_from=weekday_from,
                )
                assert got == expected, (seed, emp, kind, dow)
                checked += 1
    assert checked >= 4


def test_a_person_with_no_days_has_no_dates_and_an_unknown_person_is_not_an_error() -> None:
    window = date(2026, 11, 1)
    assert (
        matching_dates((), "frequent_absence", None, window_from=window, weekday_from=window) == []
    )


def test_at_most_max_dates_are_returned_newest_first() -> None:
    last = date(2026, 11, 29)
    emp = uuid4()
    rows = [
        SimpleNamespace(
            employee_id=emp,
            attendance_date=last - timedelta(days=i),
            bucket="ABSENT",
            late=False,
            weekday=0,
        )
        for i in range(12)
    ]
    got = matching_dates(
        rows, "frequent_absence", None, window_from=last - timedelta(days=29), weekday_from=last
    )
    assert got == [last - timedelta(days=i) for i in range(MAX_DATES)]


def test_the_sort_key_is_the_documented_order() -> None:
    a = uuid4()
    first = PatternAlertRead(employee_id=a, kind="frequent_absence", count=9, dates=[])
    second = PatternAlertRead(employee_id=a, kind="repeat_late", count=5, dates=[])
    third = PatternAlertRead(employee_id=a, kind="frequent_absence", count=5, dates=[])
    assert [alert_sort_key(x) for x in sorted([third, second, first], key=alert_sort_key)] == [
        alert_sort_key(first),
        alert_sort_key(third),
        alert_sort_key(second),
    ]
