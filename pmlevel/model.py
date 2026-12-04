"""Data classes and date helpers."""
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # "error" or "warning"
    message: str

    def line(self) -> str:
        return f"{self.code} {self.severity}: {self.message}"

    def as_dict(self) -> dict:
        return {"code": self.code, "severity": self.severity, "message": self.message}


class InputError(Exception):
    """Raised when input files have errors (PM001 to PM004)."""

    def __init__(self, findings):
        super().__init__("; ".join(f.line() for f in findings))
        self.findings = findings


@dataclass(frozen=True)
class Asset:
    asset_id: str
    name: str
    default_rate: Optional[float]


@dataclass(frozen=True)
class Reading:
    asset_id: str
    day: date
    value: float


@dataclass(frozen=True)
class Task:
    task_id: str
    asset_id: str
    description: str
    craft: str
    est_hours: float
    interval_days: Optional[int]
    interval_hours: Optional[float]
    tol_pct: float
    last_done_date: date
    last_done_meter: Optional[float]


@dataclass
class Data:
    assets: dict  # asset_id -> Asset
    readings: list
    tasks: list
    capacity: dict  # (week_start date, craft) -> hours


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def iso_week(d: date) -> str:
    year, week, _ = d.isocalendar()
    return f"{year}-W{week:02d}"
