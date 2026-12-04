"""Read and check the four CSV input files. Errors are PM001 to PM004."""
import csv
import math
import re
from datetime import datetime
from pathlib import Path

from .model import Asset, Data, Finding, InputError, Reading, Task, monday

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

ASSET_COLS = ["asset_id", "name", "default_rate_h_per_day"]
METER_COLS = ["asset_id", "date", "reading"]
TASK_COLS = ["task_id", "asset_id", "description", "craft", "est_hours", "interval_days",
             "interval_hours", "tol_pct", "last_done_date", "last_done_meter"]
CAP_COLS = ["week_start", "craft", "hours"]


def _err(errs, code, msg):
    errs.append(Finding(code, "error", msg))


def _rows(folder, name, cols, errs):
    """Return (line number, row) pairs, or [] after a PM001 error."""
    path = Path(folder) / name
    if not path.is_file():
        _err(errs, "PM001", f"{name}: file not found")
        return []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        missing = [c for c in cols if c not in (reader.fieldnames or [])]
        if missing:
            _err(errs, "PM001", f"{name}: missing column {', '.join(missing)}")
            return []
        return [(n, row) for n, row in enumerate(reader, start=2)]


def _date(value, where, errs):
    value = (value or "").strip()
    if DATE_RE.match(value):
        try:
            return datetime.strptime(value, "%Y-%m-%d").date()
        except ValueError:
            pass
    _err(errs, "PM001", f"{where}: bad date '{value}'")
    return None


def _num(value, where, errs, optional=False, kind="nonneg"):
    """Parse a float. kind: nonneg (>= 0), pos (> 0) or any."""
    value = (value or "").strip()
    if value == "":
        if not optional:
            _err(errs, "PM001", f"{where}: value is empty")
        return None
    try:
        number = float(value)
    except ValueError:
        number = math.nan
    bad = not math.isfinite(number)
    bad = bad or (kind == "nonneg" and number < 0) or (kind == "pos" and number <= 0)
    if bad:
        _err(errs, "PM001", f"{where}: bad number '{value}'")
        return None
    return number


def _whole(value, where, errs):
    number = _num(value, where, errs, optional=True, kind="any")
    if number is not None and number != int(number):
        _err(errs, "PM001", f"{where}: days must be a whole number")
        return None
    return None if number is None else int(number)


def read_assets(folder, errs):
    assets = {}
    for n, row in _rows(folder, "assets.csv", ASSET_COLS, errs):
        where = f"assets.csv line {n}"
        aid = row["asset_id"].strip()
        if not aid:
            _err(errs, "PM001", f"{where}: asset_id is empty")
            continue
        rate = _num(row["default_rate_h_per_day"], where, errs, optional=True)
        if aid in assets:
            _err(errs, "PM002", f"{where}: duplicate asset_id {aid}")
            continue
        assets[aid] = Asset(aid, row["name"].strip(), rate)
    return assets


def read_meters(folder, errs):
    out = []
    for n, row in _rows(folder, "meters.csv", METER_COLS, errs):
        where = f"meters.csv line {n}"
        day = _date(row["date"], where, errs)
        value = _num(row["reading"], where, errs)
        if day and value is not None:
            out.append(Reading(row["asset_id"].strip(), day, value))
    return out


def read_tasks(folder, errs):
    out = []
    for n, row in _rows(folder, "tasks.csv", TASK_COLS, errs):
        where = f"tasks.csv line {n}"
        before = len(errs)
        tid = row["task_id"].strip()
        if not tid:
            _err(errs, "PM001", f"{where}: task_id is empty")
        est = _num(row["est_hours"], where + " est_hours", errs, kind="pos")
        days = _whole(row["interval_days"], where + " interval_days", errs)
        hours = _num(row["interval_hours"], where + " interval_hours", errs, True, "any")
        tol = _num(row["tol_pct"], where + " tol_pct", errs, optional=True)
        done = _date(row["last_done_date"], where + " last_done_date", errs)
        meter = _num(row["last_done_meter"], where + " last_done_meter", errs, True)
        if len(errs) > before:
            continue
        if days is None and hours is None:
            _err(errs, "PM003", f"{where}: {tid} has no interval")
        elif (days is not None and days <= 0) or (hours is not None and hours <= 0):
            _err(errs, "PM003", f"{where}: {tid} has an interval <= 0")
        elif hours is not None and meter is None:
            _err(errs, "PM003", f"{where}: {tid} has interval_hours but no last_done_meter")
        else:
            out.append(Task(tid, row["asset_id"].strip(), row["description"].strip(),
                            row["craft"].strip(), est, days, hours,
                            10.0 if tol is None else tol, done, meter))
    return out


def read_capacity(folder, errs):
    out = {}
    for n, row in _rows(folder, "capacity.csv", CAP_COLS, errs):
        where = f"capacity.csv line {n}"
        week = _date(row["week_start"], where, errs)
        hours = _num(row["hours"], where, errs)
        if week is None or hours is None:
            continue
        if week != monday(week):
            _err(errs, "PM004", f"{where}: week_start {week} is not a Monday")
            continue
        key = (week, row["craft"].strip())
        out[key] = out.get(key, 0.0) + hours
    return out


def load(folder) -> Data:
    """Read all files. Raise InputError with every error found."""
    errs = []
    assets = read_assets(folder, errs)
    readings = read_meters(folder, errs)
    tasks = read_tasks(folder, errs)
    capacity = read_capacity(folder, errs)
    seen = set()
    for t in tasks:
        if t.task_id in seen:
            _err(errs, "PM002", f"duplicate task_id {t.task_id}")
        seen.add(t.task_id)
        if t.asset_id not in assets:
            _err(errs, "PM002", f"task {t.task_id}: unknown asset_id {t.asset_id}")
    for aid in sorted({r.asset_id for r in readings} - set(assets)):
        _err(errs, "PM002", f"meters.csv: unknown asset_id {aid}")
    if errs:
        raise InputError(errs)
    return Data(assets, readings, tasks, capacity)
