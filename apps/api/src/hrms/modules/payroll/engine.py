"""Pure pay-run computation (payroll plan Phase 5.2, `docs/modules/payroll/
00_PAYROLL_IMPLEMENTATION_PLAN.md` §3–4). No DB, no I/O: one employee's pay for one month is a
function of the inputs snapshotted when the run's inputs were locked (ADR-0005), so recomputing a
run always gives the same answer and every figure carries its trace (FR-PAY-024).

Rules applied here:

- **Proration by calendar days** (decision 17): a prorated component pays
  `monthly amount × paid days ÷ days in the month`. Loss of pay is therefore already excluded
  from every prorated earning — there is no separate LOP deduction line (it would count LOP
  twice). Not-employed days are neither paid nor LOP (decision 2).
- **Mid-month changes** (a CTC revision, a new structure version, a transfer between legal
  entities): the month is split into segments over which every input is constant. Paid days are
  apportioned to segments by their employed days; each segment pays its own monthly amounts.
- **Overtime** (D3): hourly rate = full-month Basic ÷ (days in month × 8); pay = hours × hourly
  rate × the multiplier of the overtime policy version that applied that day. A daily-wage
  employee's hourly rate is the daily rate ÷ 8. OT minutes with no multiplier configured are an
  error, never paid at a guessed rate.
- **Leave encashment** (D4): per day, full-month Basic ÷ days in month (a daily-wage employee's
  daily rate).
- **Daily-wage** (D5): daily rate × paid days.
- **No net rounding** (D8, decided 2026-09-24): net pay is paid to the paisa. Each line is
  rounded half-up to the paisa; nothing is rounded to the rupee.
- **Late penalty**: the closed attendance period's `late_penalty_minor_total` (each penalised late
  day's fixed amount, set on the attendance policy) is deducted as one `LATE_PENALTY` line. It
  does not reduce statutory or taxable wages.
- **Arrears** (Phase 5.5): each earlier finalised month in `arrears` is recomputed in full and
  the difference from what was paid for it becomes `ARR_<component>` lines. Statutory amounts on
  arrear wages come from that month's own recompute, not the current month's.
- **Statutory** (Phase 5.3, `statutory.py`): PF, VPF, ESI, professional tax and LWF on the
  month's earned wages, from rates snapshotted with the run. The structure's `EMPLOYER_PF` /
  `EMPLOYER_ESI` lines only split CTC (D2) and are not paid as such — the run computes the
  employer contributions from the statute instead.

Money is integer paise; days and rates are `Decimal` until the final rounding to paise
(ROUND_HALF_UP)."""

from dataclasses import dataclass, field, replace
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from hrms.modules.payroll.breakup import ARREARS_PREFIX, reserved_component_code_reason
from hrms.modules.payroll.income_tax import TDS_CODE, compute_tds
from hrms.modules.payroll.statutory import compute_statutory

ERROR = "ERROR"
WARNING = "WARNING"

_ZERO = Decimal(0)
_HOURS_PER_DAY = Decimal(8)
_MINUTES_PER_HOUR = Decimal(60)

#: Structure lines that only split CTC (D2); in a pay run they are replaced by the statutory
#: computation on earned wages (Phase 5.3).
_STATUTORY_STRUCTURE_LINES = frozenset({"EMPLOYER_PF", "EMPLOYER_ESI"})

#: Issues from recomputing an earlier month that do not stop its arrears being paid.
_ARREARS_IGNORED_ISSUES = frozenset(
    {"BANK_MISSING", "BANK_ACCOUNT_MISSING", "NEGATIVE_NET", "ZERO_NET", "UAN_MISSING",
     "ESI_IP_MISSING", "ESI_ABOVE_CEILING", "PT_RATE_MISSING", "BASIC_MISSING"}
)  # fmt: skip


@dataclass(frozen=True)
class Issue:
    code: str
    severity: str  # ERROR blocks approval; WARNING is shown only
    message: str

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "severity": self.severity, "message": self.message}


@dataclass(frozen=True)
class SegmentLine:
    """One component of a segment's salary breakup, as a full-month amount."""

    component_code: str
    component_name: str
    component_type: str  # EARNING / EMPLOYER_CONTRIBUTION
    monthly_minor: int
    is_prorated: bool
    display_order: int
    is_pf_wage: bool = False
    is_esi_wage: bool = False


@dataclass(frozen=True)
class Segment:
    """Days in the month over which every pay input is constant. `valid` is False when the
    snapshot could not resolve a pay for it (an error was recorded then) — its days still count
    when apportioning paid days, so they are never paid at another segment's rate."""

    date_from: date
    date_to: date
    employed_days: int
    pay_basis: str | None  # MONTHLY / DAILY_WAGE
    valid: bool
    daily_rate_minor: int | None = None
    pf_applicable: bool = False
    esi_applicable: bool = False
    lines: tuple[SegmentLine, ...] = ()


@dataclass(frozen=True)
class OvertimeInput:
    day_class: str
    multiplier: Decimal | None
    minutes: int


@dataclass(frozen=True)
class EncashmentInput:
    ledger_entry_id: str
    days: Decimal
    effective_date: date


@dataclass(frozen=True)
class EmployeeInput:
    days_in_month: int
    paid_days: Decimal | None  # None: a summary frozen before PAY-002 — refused
    has_summary: bool
    segments: tuple[Segment, ...]
    # The summary's own `payable_days` (employed days in the attendance period); `None` when the
    # summary predates it. Only used to bound `paid_days` (PAY-B02).
    payable_days: Decimal | None = None
    overtime: tuple[OvertimeInput, ...] = ()
    encashments: tuple[EncashmentInput, ...] = ()
    bank: dict[str, Any] | None = None
    snapshot_issues: tuple[Issue, ...] = ()
    # Phase 5.3 — `{"month_end", "profile", "employee", "rates"}` (see `statutory.py`); `None`
    # only for inputs locked before statutory deductions existed, which are refused.
    statutory: dict[str, Any] | None = None
    # Phase 5.6 — `{"period_month", "profile", "ytd_taxable_earnings_minor",
    # "ytd_tds_deducted_minor", "rate"}` (see `income_tax.py`). `None` for inputs locked before
    # TDS existed, and always `None` on an arrears item's nested inputs — TDS is computed only
    # for the outer, current month (see `income_tax.py`'s scope notes).
    income_tax: dict[str, Any] | None = None
    # Phase 5.5 — earlier finalised months to recompute and pay the difference for.
    arrears: tuple["ArrearsInput", ...] = ()
    # The attendance summary's late-day penalty total (paise); 0 on summaries frozen before it.
    late_penalty_minor: int = 0
    # Not employed in this month: only money owed for earlier months is paid (a leaver, or someone
    # added after they had already left).
    arrears_only: bool = False


@dataclass(frozen=True)
class PaidLine:
    amount_minor: int
    line_type: str
    component_name: str
    display_order: int


@dataclass(frozen=True)
class ArrearsInput:
    """One earlier month: its inputs as they should have been (current salary data, the frozen
    attendance plus any day corrections, that month's statutory rates) and what has already been
    paid for it — the month's run plus arrears paid for it since."""

    month: str  # YYYY-MM
    pay_run_id: str
    reasons: tuple[str, ...]
    inputs: EmployeeInput
    paid: dict[str, PaidLine]


@dataclass(frozen=True)
class ComputedLine:
    component_code: str
    component_name: str
    line_type: str  # EARNING / DEDUCTION / EMPLOYER_CONTRIBUTION / ROUNDING
    full_monthly_minor: int | None
    amount_minor: int
    display_order: int
    trace: dict[str, Any]


@dataclass(frozen=True)
class EmployeeResult:
    lines: list[ComputedLine] = field(default_factory=list)
    gross_minor: int = 0
    deductions_minor: int = 0
    employer_contributions_minor: int = 0
    net_before_rounding_minor: int = 0
    rounding_minor: int = 0
    net_minor: int = 0
    issues: list[Issue] = field(default_factory=list)

    @property
    def has_error(self) -> bool:
        return any(issue.severity == ERROR for issue in self.issues)


def _paise(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _num(value: Decimal) -> str:
    return format(value.normalize(), "f") if value != 0 else "0"


@dataclass
class _Accumulator:
    name: str
    line_type: str
    display_order: int
    full: Decimal = _ZERO
    amount: Decimal = _ZERO
    parts: list[dict[str, Any]] = field(default_factory=list)
    is_pf_wage: bool = False
    is_esi_wage: bool = False


def _paid_days_issue(inputs: EmployeeInput, total_employed: int) -> Issue | None:
    paid = inputs.paid_days
    assert paid is not None
    if paid < 0:
        return Issue("PAID_DAYS_INVALID", ERROR, f"Paid days ({_num(paid)}) cannot be negative")
    ceiling = min(total_employed, inputs.days_in_month)
    if paid > ceiling:
        return Issue(
            "PAID_DAYS_EXCEED_EMPLOYED", ERROR,
            f"Paid days ({_num(paid)}) exceed the {ceiling} day(s) the employee was employed in "
            "this legal entity during the month — the attendance summary and the employment "
            "records disagree; fix the source and lock the inputs again",
        )  # fmt: skip
    if inputs.payable_days is not None and paid > inputs.payable_days:
        return Issue(
            "PAID_DAYS_EXCEED_PAYABLE", ERROR,
            f"Paid days ({_num(paid)}) exceed the summary's payable days "
            f"({_num(inputs.payable_days)}) — the attendance summary is inconsistent",
        )  # fmt: skip
    return None


def compute_employee(inputs: EmployeeInput) -> EmployeeResult:
    issues = list(inputs.snapshot_issues)
    days = Decimal(inputs.days_in_month)

    if inputs.arrears_only:
        return _finish(inputs, [], issues)
    if not inputs.has_summary:
        return EmployeeResult(issues=issues)  # the snapshot already recorded why
    if inputs.paid_days is None:
        issues.append(Issue(
            "SUMMARY_UNUSABLE", ERROR,
            "The attendance summary has no paid days (frozen before paid days existed) — "
            "reopen and close the attendance period again",
        ))  # fmt: skip
        return EmployeeResult(issues=issues)

    total_employed = sum(s.employed_days for s in inputs.segments)

    if total_employed == 0:
        if inputs.paid_days != 0:
            issues.append(Issue(
                "NOT_EMPLOYED", ERROR,
                "The attendance summary has paid days but the employee has no employment in "
                "this legal entity during the month",
            ))  # fmt: skip
        return EmployeeResult(issues=issues)

    # PAY-B02: paid days can never exceed the days the employee was employed in this legal entity
    # (`total_employed`, never more than the month), nor the summary's own payable days — the
    # attendance invariant is `paid + lop + unpaid_off = payable`. Salary is prorated as
    # amount × paid ÷ days_in_month, so a bigger figure would silently overpay. Refuse instead.
    # (zero employed days with paid days is the NOT_EMPLOYED case above)
    bound_issue = _paid_days_issue(inputs, total_employed)
    if bound_issue is not None:
        issues.append(bound_issue)
        return EmployeeResult(issues=issues)

    # PAY-B03: a structure line may never share its code with a line the run computes itself —
    # the two would overwrite each other and one of them would vanish from the payslip.
    clashes = sorted({
        line.component_code
        for segment in inputs.segments
        for line in segment.lines
        if reserved_component_code_reason(line.component_code) is not None
    })  # fmt: skip
    if clashes:
        issues.append(Issue(
            "COMPONENT_CODE_RESERVED", ERROR,
            f"Salary component code(s) {', '.join(clashes)} clash with lines the pay run computes "
            "itself — rename the component(s), publish the structure again and lock the inputs "
            "again",
        ))  # fmt: skip
        return EmployeeResult(issues=issues)

    accumulators: dict[str, _Accumulator] = {}
    basic_full = _ZERO  # full-month Basic, weighted across segments (D3/D4 base)
    gross_full = _ZERO
    daily_rate: Decimal | None = None
    basis_of_last: str | None = None

    for segment in inputs.segments:
        weight = Decimal(segment.employed_days) / Decimal(total_employed)
        paid = inputs.paid_days * weight
        if not segment.valid:
            continue
        basis_of_last = segment.pay_basis
        span = {
            "from": segment.date_from.isoformat(),
            "to": segment.date_to.isoformat(),
            "employed_days": segment.employed_days,
            "paid_days": _num(paid),
        }
        if segment.pay_basis == "DAILY_WAGE":
            rate = Decimal(segment.daily_rate_minor or 0)
            daily_rate = rate
            acc = accumulators.setdefault(
                "DAILY_WAGES",
                _Accumulator("Daily wages", "EARNING", 5, is_pf_wage=True, is_esi_wage=True),
            )
            acc.amount += rate * paid
            acc.parts.append({**span, "daily_rate_minor": int(rate)})
            continue
        for line in segment.lines:
            if line.component_code in _STATUTORY_STRUCTURE_LINES:
                continue  # splits CTC only; the run computes these from the statute (5.3)
            monthly = Decimal(line.monthly_minor)
            acc = accumulators.setdefault(
                line.component_code,
                _Accumulator(
                    line.component_name,
                    line.component_type,
                    line.display_order,
                    is_pf_wage=line.is_pf_wage,
                    is_esi_wage=line.is_esi_wage,
                ),
            )
            full = monthly * weight
            acc.full += full
            acc.amount += monthly * paid / days if line.is_prorated else full
            acc.parts.append({**span, "monthly_minor": line.monthly_minor,
                              "prorated": line.is_prorated})  # fmt: skip
            if line.component_type == "EARNING":
                gross_full += full
                if line.component_code == "BASIC":
                    basic_full += full

    # Base for overtime and encashment rates.
    if basis_of_last == "DAILY_WAGE" and daily_rate is not None:
        hourly = daily_rate / _HOURS_PER_DAY
        day_rate = daily_rate
        rate_basis = "daily rate"
    else:
        base = basic_full
        rate_basis = "Basic"
        if base == 0 and gross_full > 0 and (inputs.overtime or inputs.encashments):
            base = gross_full
            rate_basis = "gross (no Basic component)"
            issues.append(Issue(
                "BASIC_MISSING", WARNING,
                "The salary structure has no BASIC component — overtime and encashment are "
                "paid on gross",
            ))  # fmt: skip
        hourly = base / (days * _HOURS_PER_DAY)
        day_rate = base / days

    overtime_parts: list[dict[str, Any]] = []
    overtime_amount = _ZERO
    for ot in inputs.overtime:
        if ot.minutes <= 0:
            continue
        if ot.multiplier is None:
            issues.append(Issue(
                "OT_MULTIPLIER_MISSING", ERROR,
                f"{ot.minutes} approved overtime minutes ({ot.day_class}) have no multiplier in "
                "the overtime policy — set one and lock the inputs again",
            ))  # fmt: skip
            continue
        amount = Decimal(ot.minutes) / _MINUTES_PER_HOUR * hourly * ot.multiplier
        overtime_amount += amount
        overtime_parts.append({
            "day_class": ot.day_class, "minutes": ot.minutes,
            "multiplier": _num(ot.multiplier), "amount_minor": _paise(amount),
        })  # fmt: skip
    if overtime_parts:
        accumulators["OVERTIME"] = _Accumulator(
            "Overtime",
            "EARNING",
            80,
            amount=overtime_amount,
            parts=overtime_parts,
            is_esi_wage=True,  # ESI wages include overtime; PF wages do not
        )

    encash_parts: list[dict[str, Any]] = []
    encash_amount = _ZERO
    for entry in inputs.encashments:
        amount = entry.days * day_rate
        encash_amount += amount
        encash_parts.append({
            "ledger_entry_id": entry.ledger_entry_id, "days": _num(entry.days),
            "effective_date": entry.effective_date.isoformat(), "amount_minor": _paise(amount),
        })  # fmt: skip
    if encash_parts:
        accumulators["LEAVE_ENCASHMENT"] = _Accumulator(
            "Leave encashment", "EARNING", 85, amount=encash_amount, parts=encash_parts
        )

    lines: list[ComputedLine] = []
    for code, acc in accumulators.items():
        if code == "OVERTIME":
            formula = f"hours × ({rate_basis} ÷ ({inputs.days_in_month} days × 8 h)) × multiplier"
            extra = {"hourly_rate_minor": _num(hourly.quantize(Decimal("0.0001")))}
        elif code == "LEAVE_ENCASHMENT":
            formula = f"days × ({rate_basis} ÷ {inputs.days_in_month} days)"
            extra = {"day_rate_minor": _num(day_rate.quantize(Decimal("0.0001")))}
        elif code == "DAILY_WAGES":
            formula = "daily rate × paid days"
            extra = {}
        else:
            formula = f"monthly amount × paid days ÷ {inputs.days_in_month} days"
            extra = {}
        is_monthly_component = code not in ("OVERTIME", "LEAVE_ENCASHMENT", "DAILY_WAGES")
        lines.append(ComputedLine(
            component_code=code,
            component_name=acc.name,
            line_type=acc.line_type,
            full_monthly_minor=_paise(acc.full) if is_monthly_component else None,
            amount_minor=_paise(acc.amount),
            display_order=acc.display_order,
            trace={"formula": formula, "days_in_month": inputs.days_in_month,
                   "paid_days": _num(inputs.paid_days), "parts": acc.parts, **extra},
        ))  # fmt: skip

    gross = sum(line.amount_minor for line in lines if line.line_type == "EARNING")

    # Phase 5.3 — statutory deductions and employer contributions on the month's earned wages.
    if inputs.statutory is None:
        issues.append(Issue(
            "STATUTORY_NOT_SNAPSHOTTED", ERROR,
            "These inputs were locked before statutory deductions existed — roll the run back to "
            "draft and lock its inputs again",
        ))  # fmt: skip
    else:
        pf_wages = sum(_paise(a.amount) for a in accumulators.values() if a.is_pf_wage)
        esi_wages = sum(_paise(a.amount) for a in accumulators.values() if a.is_esi_wage)
        stat = inputs.statutory
        result = compute_statutory(
            month_end=stat["month_end"],
            paid_days=inputs.paid_days,
            gross_minor=gross,
            pf_wages_minor=pf_wages,
            esi_wages_minor=esi_wages,
            profile=stat.get("profile"),
            employee=stat.get("employee") or {},
            rates=stat.get("rates") or {},
            pf_windows=stat.get("pf_windows"),
        )
        issues.extend(Issue(i.code, i.severity, i.message) for i in result.issues)
        lines.extend(
            ComputedLine(
                component_code=line.component_code,
                component_name=line.component_name,
                line_type=line.line_type,
                full_monthly_minor=None,
                amount_minor=line.amount_minor,
                display_order=line.display_order,
                trace=line.trace,
            )
            for line in result.lines
        )

    if inputs.late_penalty_minor > 0:
        lines.append(ComputedLine(
            component_code="LATE_PENALTY",
            component_name="Late arrival penalty",
            line_type="DEDUCTION",
            full_monthly_minor=None,
            amount_minor=inputs.late_penalty_minor,
            display_order=150,
            trace={"formula": "sum of the penalised late days' fixed amounts (attendance policy)",
                   "amount_minor": inputs.late_penalty_minor},
        ))  # fmt: skip

    return _finish(inputs, lines, issues)


def _finish(
    inputs: EmployeeInput, lines: list[ComputedLine], issues: list[Issue]
) -> EmployeeResult:
    """Adds arrears and income tax to the month's own lines, then the totals and net-pay checks."""
    arrear_lines, arrear_issues = _arrears(inputs.arrears)
    lines.extend(arrear_lines)
    issues.extend(arrear_issues)
    gross = sum(line.amount_minor for line in lines if line.line_type == "EARNING")

    # Phase 5.6 — income tax (TDS), new regime only (`income_tax.py` documents the full v1
    # scope). Runs on the month's total gross including arrears — correct under cash-basis TDS,
    # since arrears money is taxed in the month it is actually paid, not the month it was earned.
    # `income_tax` is `None` for inputs locked before TDS existed and for every arrears item's
    # nested inputs (TDS is never recomputed for a historical month) — silently no TDS line,
    # the same tolerance `compute_statutory` itself has for a missing profile.
    if inputs.income_tax is not None:
        it = inputs.income_tax
        tds_result = compute_tds(
            period_month=it["period_month"],
            this_month_taxable_earnings_minor=gross,
            ytd_taxable_earnings_minor=it["ytd_taxable_earnings_minor"],
            ytd_tds_deducted_minor=it["ytd_tds_deducted_minor"],
            profile=it.get("profile"),
            rate=it.get("rate"),
            recurring_monthly_minor=_recurring_monthly(inputs, lines),
            is_last_month=bool(it.get("leaves_this_month"))
            or _leaves_before_month_end(inputs, it["period_month"]),
        )
        issues.extend(Issue(i.code, i.severity, i.message) for i in tds_result.issues)
        lines.extend(
            ComputedLine(
                component_code=line.component_code,
                component_name=line.component_name,
                line_type=line.line_type,
                full_monthly_minor=None,
                amount_minor=line.amount_minor,
                display_order=line.display_order,
                trace=line.trace,
            )
            for line in tds_result.lines
        )

    deductions = sum(line.amount_minor for line in lines if line.line_type == "DEDUCTION")
    employer = sum(line.amount_minor for line in lines if line.line_type == "EMPLOYER_CONTRIBUTION")
    # D8 (2026-09-24): net pay is not rounded — it is paid to the paisa. `rounding_minor` and the
    # `ROUNDING` line type stay in the schema so rounding can be switched on later without a
    # migration.
    net_raw = gross - deductions
    net = net_raw
    rounding = 0
    lines.sort(key=lambda line: (line.display_order, line.component_code))

    if net < 0:
        issues.append(Issue("NEGATIVE_NET", ERROR, "Net pay is negative"))
    elif net == 0:
        issues.append(Issue("ZERO_NET", WARNING, "Net pay is zero for an employed employee"))

    if net > 0:
        bank = inputs.bank
        if bank is None:
            issues.append(Issue("BANK_MISSING", ERROR, "No bank or payment details on file"))
        elif bank.get("payment_mode") == "BANK" and not bank.get("account_last4"):
            issues.append(Issue(
                "BANK_ACCOUNT_MISSING", ERROR, "Paid by bank transfer but no account number"
            ))  # fmt: skip

    return EmployeeResult(
        lines=lines,
        gross_minor=gross,
        deductions_minor=deductions,
        employer_contributions_minor=employer,
        net_before_rounding_minor=net_raw,
        rounding_minor=rounding,
        net_minor=net,
        issues=issues,
    )


def _recurring_monthly(inputs: EmployeeInput, lines: list[ComputedLine]) -> int:
    """The regular pay expected in each later month: the latest salary's full monthly earnings, or
    a daily-wage employee's wages this month. Overtime, encashment and arrears do not repeat."""
    if not inputs.segments:
        return 0
    last = max(inputs.segments, key=lambda s: s.date_from)
    if last.pay_basis == "DAILY_WAGE":
        return sum(line.amount_minor for line in lines if line.component_code == "DAILY_WAGES")
    return sum(line.monthly_minor for line in last.lines if line.component_type == "EARNING")


def _leaves_before_month_end(inputs: EmployeeInput, period_month: date) -> bool:
    month_end = period_month.replace(day=inputs.days_in_month)
    return all(s.date_to < month_end for s in inputs.segments)


def _arrears(items: tuple[ArrearsInput, ...]) -> tuple[list[ComputedLine], list[Issue]]:
    """FR-PAY-010 — for each earlier month, recompute it in full and pay the difference from
    what was paid, per component, as `ARR_<component>` lines of the same type (earnings add to
    gross, deductions such as PF on arrear wages add to deductions). One line per component
    across months; the month-wise breakup is in its trace."""
    lines: dict[str, dict[str, Any]] = {}
    issues: list[Issue] = []
    for item in items:
        # Income tax is never recomputed for an earlier month: the arrears are taxed as part of the
        # month that pays them. Dropped here too, for runs locked while snapshots still carried it.
        result = compute_employee(replace(item.inputs, income_tax=None))
        paid = {code: line for code, line in item.paid.items() if code != TDS_CODE}
        for issue in result.issues:
            # A held month is paid in full here, so a deduction that cannot be worked out matters.
            ignored = issue.code in _ARREARS_IGNORED_ISSUES and not (
                "HELD" in item.reasons and issue.code == "PT_RATE_MISSING"
            )
            if issue.severity == ERROR and not ignored:
                issues.append(Issue(
                    "ARREARS_FAILED", ERROR, f"Arrears for {item.month}: {issue.message}"
                ))  # fmt: skip
        recomputed = {
            line.component_code: PaidLine(
                line.amount_minor, line.line_type, line.component_name, line.display_order
            )
            for line in result.lines
            if line.line_type != "ROUNDING"
        }
        for code in sorted(set(recomputed) | set(paid)):
            now_line = recomputed.get(code)
            paid_line = paid.get(code)
            ref = now_line or paid_line
            assert ref is not None
            new_amount = now_line.amount_minor if now_line else 0
            paid_amount = paid_line.amount_minor if paid_line else 0
            difference = new_amount - paid_amount
            if difference == 0:
                continue
            key = (ARREARS_PREFIX + code)[:30]
            entry = lines.setdefault(key, {
                "name": f"{ref.component_name} arrears", "type": ref.line_type,
                "order": 300 + ref.display_order, "amount": 0, "parts": [], "source": code,
            })  # fmt: skip
            if entry["source"] != code:
                # Two long component codes that share their first 26 characters would be merged
                # into one arrears line; refuse rather than pay one under the other's name.
                issues.append(Issue(
                    "ARREARS_CODE_COLLISION", ERROR,
                    f"Arrears for components {entry['source']} and {code} would share the line "
                    f"{key} — rename one of the components",
                ))  # fmt: skip
                continue
            entry["amount"] += difference
            entry["parts"].append({
                "month": item.month, "pay_run_id": item.pay_run_id, "component_code": code,
                "recomputed_minor": new_amount, "paid_minor": paid_amount,
                "amount_minor": difference, "reasons": list(item.reasons),
            })  # fmt: skip
    computed = [
        ComputedLine(
            component_code=code,
            component_name=entry["name"],
            line_type=entry["type"],
            full_monthly_minor=None,
            amount_minor=entry["amount"],
            display_order=entry["order"],
            trace={
                "formula": "recomputed month less what was paid for it",
                "parts": entry["parts"],
            },
        )
        for code, entry in lines.items()
        if entry["amount"] != 0 or len(entry["parts"]) > 1
    ]
    return computed, issues


# ---------------------------------------------------------------------------
# Snapshot (JSONB) ⇄ engine input
# ---------------------------------------------------------------------------


def employee_input_from_snapshot(snapshot: dict[str, Any], days_in_month: int) -> EmployeeInput:
    """The inverse of what `PayRunService` writes at lock-inputs — kept next to the engine so the
    snapshot shape has one reader."""
    summary = snapshot.get("summary")
    paid = summary.get("paid_days") if summary else None
    return EmployeeInput(
        days_in_month=days_in_month,
        paid_days=Decimal(paid) if paid is not None else None,
        has_summary=summary is not None,
        payable_days=(
            Decimal(summary["payable_days"])
            if summary and summary.get("payable_days") is not None
            else None
        ),
        segments=tuple(
            Segment(
                date_from=date.fromisoformat(s["from"]),
                date_to=date.fromisoformat(s["to"]),
                employed_days=int(s["employed_days"]),
                pay_basis=s.get("pay_basis"),
                valid=bool(s.get("valid")),
                daily_rate_minor=s.get("daily_rate_minor"),
                pf_applicable=bool(s.get("pf_applicable")),
                esi_applicable=bool(s.get("esi_applicable")),
                lines=tuple(
                    SegmentLine(
                        component_code=line["component_code"],
                        component_name=line["component_name"],
                        component_type=line["component_type"],
                        monthly_minor=int(line["monthly_minor"]),
                        is_prorated=bool(line["is_prorated"]),
                        display_order=int(line["display_order"]),
                        is_pf_wage=bool(line.get("is_pf_wage")),
                        is_esi_wage=bool(line.get("is_esi_wage")),
                    )
                    for line in s.get("lines", [])
                ),
            )
            for s in snapshot.get("segments", [])
        ),
        overtime=tuple(
            OvertimeInput(
                day_class=o["day_class"],
                multiplier=Decimal(o["multiplier"]) if o.get("multiplier") is not None else None,
                minutes=int(o["minutes"]),
            )
            for o in snapshot.get("overtime", [])
        ),
        encashments=tuple(
            EncashmentInput(
                ledger_entry_id=e["ledger_entry_id"],
                days=Decimal(e["days"]),
                effective_date=date.fromisoformat(e["effective_date"]),
            )
            for e in snapshot.get("encashments", [])
        ),
        bank=snapshot.get("bank"),
        late_penalty_minor=int((summary or {}).get("late_penalty_minor_total") or 0),
        snapshot_issues=tuple(
            Issue(i["code"], i["severity"], i["message"]) for i in snapshot.get("issues", [])
        ),
        arrears_only=bool(snapshot.get("arrears_only")),
        statutory=_statutory_from_snapshot(snapshot.get("statutory")),
        income_tax=_income_tax_from_snapshot(snapshot.get("income_tax")),
        arrears=tuple(
            ArrearsInput(
                month=item["month"],
                pay_run_id=item["pay_run_id"],
                reasons=tuple(item.get("reasons", [])),
                inputs=employee_input_from_snapshot(item["snapshot"], int(item["days_in_month"])),
                paid={
                    code: PaidLine(
                        int(p["amount_minor"]),
                        p["line_type"],
                        p["component_name"],
                        int(p["display_order"]),
                    )
                    for code, p in item["paid"].items()
                },
            )
            for item in snapshot.get("arrears", [])
        ),
    )


def _statutory_from_snapshot(block: dict[str, Any] | None) -> dict[str, Any] | None:
    if block is None:
        return None
    employee = dict(block.get("employee") or {})
    if employee.get("date_of_birth"):
        employee["date_of_birth"] = date.fromisoformat(employee["date_of_birth"])
    return {**block, "month_end": date.fromisoformat(block["month_end"]), "employee": employee}


def _income_tax_from_snapshot(block: dict[str, Any] | None) -> dict[str, Any] | None:
    if block is None:
        return None
    return {**block, "period_month": date.fromisoformat(block["period_month"])}
