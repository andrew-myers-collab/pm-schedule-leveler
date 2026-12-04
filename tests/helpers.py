"""Fixtures shared by the tests."""
import contextlib
import io
import tempfile
from datetime import date, timedelta
from pathlib import Path

from pmlevel import cli

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples" / "plant"
TODAY = date(2026, 12, 1)

ASSETS = ["DEMO-PUMP-01,Demo pump,", "DEMO-COMP-02,Demo compressor,"]
METERS = ["DEMO-COMP-02,2026-11-21,1440", "DEMO-COMP-02,2026-12-01,1600"]
TASKS = [
    "PM-001,DEMO-PUMP-01,Lubricate bearings,MECH,1.5,30,,10,2026-11-01,",
    "PM-002,DEMO-COMP-02,Change oil filter,MECH,2.0,,500,10,2026-10-20,1200",
]
CAPACITY = [f"{date(2026, 11, 30) + timedelta(days=7 * i)},MECH,40" for i in range(16)]

_KEEP = []  # keep temp folders alive until the test run ends

HEADERS = {
    "assets.csv": "asset_id,name,default_rate_h_per_day",
    "meters.csv": "asset_id,date,reading",
    "tasks.csv": "task_id,asset_id,description,craft,est_hours,interval_days,interval_hours,"
                 "tol_pct,last_done_date,last_done_meter",
    "capacity.csv": "week_start,craft,hours",
}


def make_dir(assets=ASSETS, meters=METERS, tasks=TASKS, capacity=CAPACITY, skip=()):
    """Write a fixture folder in a temp dir and return its path (a TemporaryDirectory)."""
    tmp = tempfile.TemporaryDirectory()
    _KEEP.append(tmp)
    for name, rows in (("assets.csv", assets), ("meters.csv", meters),
                       ("tasks.csv", tasks), ("capacity.csv", capacity)):
        if name not in skip:
            text = "\n".join([HEADERS[name]] + list(rows)) + "\n"
            (Path(tmp.name) / name).write_text(text, encoding="utf-8", newline="\n")
    return tmp


def run(*argv):
    """Run the CLI. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = cli.main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()
