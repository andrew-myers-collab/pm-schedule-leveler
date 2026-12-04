"""Recurring occurrences inside the horizon."""
from dataclasses import dataclass
from datetime import date, timedelta

from .model import monday


@dataclass(frozen=True)
class Occurrence:
    task_id: str
    occurrence: int
    nominal: date
    window_start: date
    window_end: date
    craft: str
    est_hours: float


def horizon(today, weeks):
    """Return (first Monday, last Sunday) of the horizon."""
    start = monday(today)
    return start, start + timedelta(days=7 * weeks - 1)


def occurrences(dues, today, weeks):
    """Occurrences with nominal due on or before the horizon end."""
    _, end = horizon(today, weeks)
    out = []
    for due in dues:
        nominal, k = due.nominal, 1
        while nominal <= end:
            if k == 1 and due.status == "overdue":
                ws = we = today
            else:
                ws = nominal - timedelta(days=due.tol_days)
                we = nominal + timedelta(days=due.tol_days)
            out.append(Occurrence(due.task.task_id, k, nominal, ws, we,
                                  due.task.craft, due.task.est_hours))
            nominal += timedelta(days=due.step_days)
            k += 1
    return out
