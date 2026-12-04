import csv
import io
import json
import unittest
from pathlib import Path

from pmlevel.report import SCHEDULE_COLS
from tests.helpers import SAMPLES, TODAY, make_dir, run

T = ["--today", str(TODAY)]


class CliTests(unittest.TestCase):
    def test_overdue_exit_codes(self):
        code, out, _ = run("overdue", "--data", SAMPLES, *T)
        self.assertEqual(code, 1)
        rows = out.split("\n\n")[0].splitlines()[1:]
        self.assertEqual([r.split()[0] for r in rows], ["PM-026", "PM-021", "PM-039"])  # oldest first
        code, out, _ = run("overdue", "--data", make_dir().name, *T)
        self.assertEqual(code, 0)
        self.assertIn("No overdue tasks.", out)

    def test_level_exit_1_with_pm020(self):
        code, out, _ = run("level", "--data", SAMPLES, *T, "--weeks", 12)
        self.assertEqual(code, 1)
        self.assertIn("PM020 warning: ELEC week 2026-W51", out)
        self.assertRegex(out, r"MECH peak \d+\.\d\d -> \d+\.\d\d h, peak/avg \d+\.\d\d -> \d+\.\d\d")

    def test_level_exit_0_on_clean_fixture(self):
        code, _, _ = run("level", "--data", make_dir().name, *T)
        self.assertEqual(code, 0)

    def test_exit_2_on_bad_input(self):
        code, out, err = run("due", "--data", make_dir(skip=("tasks.csv",)).name, *T)
        self.assertEqual((code, out), (2, ""))
        self.assertIn("PM001 error", err)

    def test_json_keys_sorted(self):
        def check(pairs):
            keys = [k for k, _ in pairs]
            self.assertEqual(keys, sorted(keys))
            return dict(pairs)
        for cmd in (["level"], ["due"], ["overdue"], ["upcoming"], ["check"]):
            _, out, _ = run(*cmd, "--data", SAMPLES, *T, "--format", "json")
            json.loads(out, object_pairs_hook=check)

    def test_out_file_columns(self):
        tmp = make_dir()
        path = Path(tmp.name) / "schedule.csv"
        code, _, _ = run("level", "--data", tmp.name, *T, "--out", path)
        self.assertEqual(code, 0)
        rows = list(csv.reader(io.StringIO(path.read_text(encoding="utf-8"))))
        self.assertEqual(rows[0], SCHEDULE_COLS)
        self.assertEqual(len(rows), 1 + 6)  # 3 + 3 occurrences of the two fixture tasks

    def test_due_columns_and_upcoming_window(self):
        _, out, _ = run("due", "--data", make_dir().name, *T, "--format", "csv")
        self.assertEqual(out.splitlines()[0],
                         "task_id,asset_id,basis,nominal_due,window_start,window_end,status,est_hours,craft")
        _, out, _ = run("upcoming", "--data", make_dir().name, *T, "--days", 7, "--format", "csv")
        self.assertEqual([r.split(",")[0] for r in out.splitlines()[1:]], ["PM-001", "PM-002"])
        _, out, _ = run("upcoming", "--data", make_dir().name, *T, "--days", 3, "--format", "csv")
        self.assertEqual([r.split(",")[0] for r in out.splitlines()[1:]], ["PM-001"])

    def test_check_lists_findings(self):
        code, out, _ = run("check", "--data", SAMPLES, *T)
        self.assertEqual(code, 0)
        for token in ("PM005", "PM010", "PM030"):
            self.assertIn(token, out)


if __name__ == "__main__":
    unittest.main()
