"""Command line: due, overdue, upcoming, level, check."""
import argparse
import sys
from datetime import date

from . import report
from .due import analyze, days_late
from .level import level
from .model import InputError
from .occur import occurrences
from .readers import load


def _day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad date '{text}', use YYYY-MM-DD")


def _parser():
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data", required=True, help="folder with the four CSV files")
    common.add_argument("--today", type=_day, default=None, help="YYYY-MM-DD (default: system date)")
    common.add_argument("--format", choices=["text", "json", "csv"], default="text")
    p = argparse.ArgumentParser(prog="pmlevel", description="Level PM tasks into the least-loaded week.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("due", parents=[common], help="due date and window of each task")
    sub.add_parser("overdue", parents=[common], help="late tasks, oldest first")
    up = sub.add_parser("upcoming", parents=[common], help="occurrences due soon")
    up.add_argument("--days", type=int, default=30)
    lv = sub.add_parser("level", parents=[common], help="level the schedule")
    lv.add_argument("--weeks", type=int, default=12)
    lv.add_argument("--out", help="write the schedule CSV here")
    sub.add_parser("check", parents=[common], help="data findings only")
    return p


def _emit(fmt, key, cols, records, findings, empty):
    """Print one table plus findings in the chosen format."""
    if fmt == "json":
        print(report.to_json({key: records, "findings": [f.as_dict() for f in findings]}))
    elif fmt == "csv":
        print(report.csv_text(cols, records), end="")
        for f in findings:
            print(f.line(), file=sys.stderr)
    else:
        print(report.text_table(cols, records) if records else empty)
        if findings or key != "findings":
            print("\n" + report.findings_text(findings))


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    today = args.today or date.today()
    try:
        data = load(args.data)
    except InputError as e:
        for f in e.findings:
            print(f.line(), file=sys.stderr)
        return 2
    dues, findings = analyze(data, today)
    fmt, cmd = args.format, args.command
    if cmd == "due":
        _emit(fmt, "tasks", report.DUE_COLS, report.due_records(dues), findings, "No tasks.")
        return 0
    if cmd == "overdue":
        late = sorted((d for d in dues if d.status == "overdue"),
                      key=lambda d: (d.nominal, d.task.task_id))
        recs = report.due_records(late)
        for r, d in zip(recs, late):
            r["days_late"] = days_late(d, today)
        _emit(fmt, "tasks", report.OVERDUE_COLS, recs, findings, "No overdue tasks.")
        return 1 if late else 0
    if cmd == "upcoming":
        weeks = args.days // 7 + 2
        end = today.toordinal() + args.days
        occs = [o for o in occurrences(dues, today, weeks)
                if today.toordinal() <= o.nominal.toordinal() <= end]
        occs.sort(key=lambda o: (o.nominal, o.task_id, o.occurrence))
        asset_of = {d.task.task_id: d.task.asset_id for d in dues}
        _emit(fmt, "occurrences", report.UPCOMING_COLS, report.upcoming_records(occs, asset_of),
              findings, "No upcoming occurrences.")
        return 0
    if cmd == "check":
        recs = [f.as_dict() for f in findings]
        _emit(fmt, "findings", report.FINDING_COLS, recs, [], "No findings.")
        return 0
    result = level(occurrences(dues, today, args.weeks), data.capacity, today, args.weeks)
    all_findings = sorted(findings + result.findings, key=lambda f: (f.code, f.message))
    result.findings = all_findings
    schedule = report.schedule_records(result)
    if args.out:
        with open(args.out, "w", newline="", encoding="utf-8") as f:
            f.write(report.csv_text(report.SCHEDULE_COLS, schedule))
    if fmt == "json":
        print(report.to_json({"findings": [f.as_dict() for f in all_findings],
                              "load": report.load_records(result),
                              "peaks": report.peak_records(result), "schedule": schedule,
                              "today": today, "weeks": args.weeks}))
    elif fmt == "csv":
        print(report.csv_text(report.LOAD_COLS, report.load_records(result)), end="")
        for f in all_findings:
            print(f.line(), file=sys.stderr)
    else:
        print(report.level_text(result))
    return 1 if any(f.code in ("PM020", "PM021") for f in all_findings) else 0


if __name__ == "__main__":
    sys.exit(main())
