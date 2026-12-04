"""Write the synthetic sample plant to samples/plant. Output is deterministic."""
import csv
import random
import sys
from datetime import date, timedelta
from pathlib import Path

TODAY = date(2026, 12, 1)
KINDS = ["PUMP", "COMP", "FAN", "MOTOR", "MIXER", "CHILL", "PRESS", "OVEN", "LIFT", "PACK",
         "FILL", "CONV"]
CRAFTS = ["MECH", "ELEC", "LUBE"]
NO_METER = "DEMO-FILL-11"  # no readings and no default rate (PM030)
RESET = "DEMO-COMP-02"  # meter reset (PM005)
TASK_HEADER = ["task_id", "asset_id", "description", "craft", "est_hours", "interval_days",
               "interval_hours", "tol_pct", "last_done_date", "last_done_meter"]


def write(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)


def make_assets_and_meters(rng):
    assets, meters, latest, rates = [], [], {}, {}
    for i, kind in enumerate(KINDS, start=1):
        aid = f"DEMO-{kind}-{i:02d}"
        rate = round(rng.uniform(6, 20), 1)
        default = "" if aid == NO_METER else (f"{rate:g}" if i % 3 == 0 else "")
        assets.append([aid, f"Demo {kind.lower()} {i:02d}", default])
        rates[aid] = rate
        if aid == NO_METER:
            continue
        value = rng.randint(500, 3000)
        for d in range(90):
            value = round(value + rate * rng.uniform(0.8, 1.2), 1)
            if aid == RESET and d == 20:
                value = round(rng.uniform(5, 30), 1)
            meters.append([aid, (TODAY - timedelta(days=89 - d)).isoformat(), f"{value:g}"])
        latest[aid] = value
    return assets, meters, latest


def make_tasks(rng, latest):
    day = lambda s: date.fromisoformat(s)
    ids = [a for a in latest]
    rows = []

    def cal(asset, craft, est, days, tol, done, desc):
        rows.append([asset, desc, craft, est, days, "", tol, done, ""])

    # four 30-day MECH tasks with the same last done date (lumpy load)
    for asset in ["DEMO-PUMP-01", "DEMO-FAN-03", "DEMO-MIXER-05", "DEMO-OVEN-08"]:
        cal(asset, "MECH", 9.0, 30, 20, "2026-11-20", "Inspect drive train")
    # three overdue tasks
    cal("DEMO-PRESS-07", "MECH", 1.5, 30, 10, "2026-10-12", "Check guards")
    cal("DEMO-LIFT-09", "ELEC", 1.0, 14, 10, "2026-11-05", "Test limit switches")
    cal("DEMO-PACK-10", "LUBE", 2.0, 30, 10, "2026-10-20", "Grease chain")
    # three tight ELEC tasks in one week (no leveling can fit them) and one flexible ELEC task
    for asset in ["DEMO-CHILL-06", "DEMO-CONV-12", "DEMO-MOTOR-04"]:
        cal(asset, "ELEC", 20.0, 90, 1, "2026-09-17", "Thermograph panel")
    cal("DEMO-FAN-03", "ELEC", 6.0, 90, 10, "2026-09-16", "Replace contactors")
    # two lumpy LUBE tasks, same nominal date
    for asset in ["DEMO-PUMP-01", "DEMO-CONV-12"]:
        cal(asset, "LUBE", 12.0, 90, 15, "2026-09-18", "Oil change")
    # meter task on an asset with no rate
    rows.append([NO_METER, "Replace filter", "MECH", 1.0, "", 500, 10, "2026-11-01", 100])
    # random fill up to 40 tasks
    while len(rows) < 40:
        asset = rng.choice(ids)
        craft = rng.choice(CRAFTS)
        kind = rng.choice(["cal", "cal", "meter", "both"])
        days = rng.choice([7, 14, 30, 90])
        hours = rng.choice([250, 500, 1000])
        est = rng.choice([0.5, 1.0, 1.5]) if days == 7 else rng.choice([0.5, 1.0, 2.0, 3.0, 4.0])
        tol = rng.choice([5, 10, 15])
        done = (TODAY - timedelta(days=rng.randint(0, int(days * 0.8)))).isoformat()
        meter = max(0, round(latest[asset] - rng.uniform(0.1, 0.8) * hours))
        if kind == "cal":
            rows.append([asset, "Routine check", craft, est, days, "", tol, done, ""])
        elif kind == "meter":
            rows.append([asset, "Meter-based service", craft, est, "", hours, tol, done, meter])
        else:
            rows.append([asset, "Service, whichever first", craft, est, days, hours, tol, done, meter])
    rng.shuffle(rows)
    return [[f"PM-{i:03d}"] + r for i, r in enumerate(rows, start=1)]


def main(outdir=None):
    out = Path(outdir) if outdir else Path(__file__).resolve().parent.parent / "samples" / "plant"
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(73)
    assets, meters, latest = make_assets_and_meters(rng)
    write(out / "assets.csv", ["asset_id", "name", "default_rate_h_per_day"], assets)
    write(out / "meters.csv", ["asset_id", "date", "reading"], meters)
    write(out / "tasks.csv", TASK_HEADER, make_tasks(rng, latest))
    first = date(2026, 11, 30)
    cap = [[(first + timedelta(days=7 * i)).isoformat(), c, 40] for i in range(16) for c in CRAFTS]
    write(out / "capacity.csv", ["week_start", "craft", "hours"], cap)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
