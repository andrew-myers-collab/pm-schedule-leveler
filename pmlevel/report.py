"""Build records and render them as text, JSON or CSV."""
import csv
import io
import json
from datetime import date

from .model import iso_week

DUE_COLS = ["task_id", "asset_id", "basis", "nominal_due", "window_start", "window_end",
            "status", "est_hours", "craft"]
OVERDUE_COLS = DUE_COLS + ["days_late"]
UPCOMING_COLS = ["task_id", "asset_id", "occurrence", "nominal_due", "window_start",
                 "window_end", "est_hours", "craft"]
LOAD_COLS = ["craft", "week", "before", "after", "capacity"]
FINDING_COLS = ["code", "severity", "message"]
SCHEDULE_COLS = ["task_id", "occurrence", "nominal_due", "window_start", "window_end",
                 "week_nominal", "week_scheduled", "shift_days", "craft", "est_hours", "flag"]


def cell(v) -> str:
    if v is None:
        return ""
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def _plain(v):
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return round(v, 2)
    if isinstance(v, dict):
        return {k: _plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [_plain(x) for x in v]
    return v


def to_json(payload) -> str:
    return json.dumps(_plain(payload), sort_keys=True, indent=2)


def csv_text(cols, records) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(cols)
    for r in records:
        writer.writerow([cell(r[c]) for c in cols])
    return buf.getvalue()


def text_table(cols, records) -> str:
    rows = [cols] + [[cell(r[c]) for c in cols] for r in records]
    widths = [max(len(row[i]) for row in rows) for i in range(len(cols))]
    return "\n".join("  ".join(v.ljust(w) for v, w in zip(row, widths)).rstrip() for row in rows)


def findings_text(findings) -> str:
    if not findings:
        return "No findings."
    return f"Findings ({len(findings)})\n" + "\n".join(f.line() for f in findings)


def due_records(dues):
    return [{"task_id": d.task.task_id, "asset_id": d.task.asset_id, "basis": d.basis,
             "nominal_due": d.nominal, "window_start": d.window_start,
             "window_end": d.window_end, "status": d.status, "est_hours": d.task.est_hours,
             "craft": d.task.craft} for d in dues]


def upcoming_records(occs, asset_of):
    return [{"task_id": o.task_id, "asset_id": asset_of[o.task_id], "occurrence": o.occurrence,
             "nominal_due": o.nominal, "window_start": o.window_start,
             "window_end": o.window_end, "est_hours": o.est_hours, "craft": o.craft}
            for o in occs]


def load_records(result):
    return [{"craft": c, "week": iso_week(w), "before": result.before[c][i],
             "after": result.after[c][i], "capacity": result.capacity[c][i]}
            for c in result.crafts for i, w in enumerate(result.weeks)]


def peak_records(result):
    out = {}
    for c in result.crafts:
        pb, pa, rb, ra = result.stats(c)
        out[c] = {"peak_before": pb, "peak_after": pa, "ratio_before": rb, "ratio_after": ra}
    return out


def schedule_records(result):
    rows = [{"task_id": p.occ.task_id, "occurrence": p.occ.occurrence,
             "nominal_due": p.occ.nominal, "window_start": p.occ.window_start,
             "window_end": p.occ.window_end, "week_nominal": iso_week(p.week_nominal),
             "week_scheduled": iso_week(p.scheduled), "shift_days": p.shift_days,
             "craft": p.occ.craft, "est_hours": p.occ.est_hours, "flag": p.flag}
            for p in result.placements]
    rows.sort(key=lambda r: (r["week_scheduled"], r["craft"], r["task_id"], r["occurrence"]))
    return rows


def peak_line(result, craft) -> str:
    pb, pa, rb, ra = result.stats(craft)
    return f"{craft} peak {pb:.2f} -> {pa:.2f} h, peak/avg {rb:.2f} -> {ra:.2f}"


def level_text(result) -> str:
    recs = load_records(result)
    parts = []
    for c in result.crafts:
        rows = [{"week": r["week"], "before": r["before"], "after": r["after"],
                 "capacity": r["capacity"]} for r in recs if r["craft"] == c]
        parts.append(f"Craft {c}\n" + text_table(["week", "before", "after", "capacity"], rows))
    parts.append("\n".join(peak_line(result, c) for c in result.crafts))
    parts.append(findings_text(result.findings))
    return "\n\n".join(parts)
