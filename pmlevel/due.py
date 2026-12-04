"""Due dates, tolerance windows and status (rules 1 to 5)."""
import math
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

from .model import Finding

RATE_DAYS = 30
UPCOMING_DAYS = 30


def half_up(x: float) -> int:
    return math.floor(round(x, 9) + 0.5)


def ceil_days(x: float) -> int:
    return math.ceil(round(x, 9))


@dataclass(frozen=True)
class Rate:
    rate: Optional[float]  # hours per day
    source: str  # "readings", "default" or "none"
    latest: Optional[tuple]  # (date, reading) after the last meter reset


@dataclass(frozen=True)
class Due:
    task: object
    basis: str
    nominal: date
    tol_days: int
    window_start: date
    window_end: date
    status: str
    step_days: int


def asset_rates(data, today):
    """Return ({asset_id: Rate}, PM005 findings)."""
    findings, out = [], {}
    for aid, asset in data.assets.items():
        series = sorted((r for r in data.readings if r.asset_id == aid and r.day <= today),
                        key=lambda r: r.day)
        start = 0
        for i in range(1, len(series)):
            if series[i].value < series[i - 1].value:
                findings.append(Finding(
                    "PM005", "warning",
                    f"{aid}: reading {series[i].value:g} on {series[i].day} is lower than "
                    f"{series[i - 1].value:g} on {series[i - 1].day}"))
                start = i
        series = series[start:]
        latest = (series[-1].day, series[-1].value) if series else None
        recent = [r for r in series if (today - r.day).days <= RATE_DAYS]
        rate, source = None, "none"
        if len(recent) >= 2 and recent[-1].day != recent[0].day:
            span = (recent[-1].day - recent[0].day).days
            value = (recent[-1].value - recent[0].value) / span
            if value > 0:
                rate, source = value, "readings"
        if rate is None and asset.default_rate:
            rate, source = asset.default_rate, "default"
        out[aid] = Rate(rate, source, latest)
    return out, findings


def status_of(today, window_start, window_end, nominal):
    if today > window_end:
        return "overdue"
    if window_start <= today:
        return "due"
    if nominal <= today + timedelta(days=UPCOMING_DAYS):
        return "upcoming"
    return "planned"


def compute_due(task, rate, today):
    """Return (Due or None, findings) for one task."""
    findings, cal, met = [], None, None
    if task.interval_days:
        tol = max(1, half_up(task.interval_days * task.tol_pct / 100))
        cal = (task.last_done_date + timedelta(days=task.interval_days), tol, task.interval_days)
    if task.interval_hours:
        if rate.rate:
            day, reading = rate.latest or (task.last_done_date, task.last_done_meter)
            remaining = task.last_done_meter + task.interval_hours - reading
            due = day + timedelta(days=ceil_days(remaining / rate.rate))
            tol = max(1, half_up(task.interval_hours * task.tol_pct / 100 / rate.rate))
            met = (due, tol, max(1, ceil_days(task.interval_hours / rate.rate)))
        else:
            left_out = "" if cal else "; task left out"
            findings.append(Finding(
                "PM030", "warning",
                f"{task.task_id}: no run rate for {task.asset_id}, meter basis skipped{left_out}"))
    if cal and met:
        basis = "both:meter" if met[0] < cal[0] else "both:calendar"
        pick = met if met[0] < cal[0] else cal
    elif cal:
        basis, pick = "calendar", cal  # also when the meter basis was skipped
    elif met:
        basis, pick = "meter", met
    else:
        return None, findings
    nominal, tol, step = pick
    ws, we = nominal - timedelta(days=tol), nominal + timedelta(days=tol)
    return Due(task, basis, nominal, tol, ws, we, status_of(today, ws, we, nominal), step), findings


def analyze(data, today):
    """Return (dues sorted by task_id, all findings sorted)."""
    rates, findings = asset_rates(data, today)
    dues = []
    for task in sorted(data.tasks, key=lambda t: t.task_id):
        due, found = compute_due(task, rates[task.asset_id], today)
        findings += found
        if due:
            dues.append(due)
            if due.status == "overdue":
                late = (today - due.nominal).days
                findings.append(Finding(
                    "PM010", "warning",
                    f"{task.task_id}: overdue, nominal due {due.nominal}, {late} days late"))
    findings.sort(key=lambda f: (f.code, f.message))
    return dues, findings


def days_late(due, today) -> int:
    return (today - due.nominal).days
