import random
import unittest
from datetime import date, timedelta

from pmlevel import report
from pmlevel.due import analyze
from pmlevel.level import level
from pmlevel.occur import Occurrence, occurrences
from pmlevel.readers import load
from tests.helpers import SAMPLES, TODAY

W49 = date(2026, 11, 30)
W50, W51 = W49 + timedelta(days=7), W49 + timedelta(days=14)
D = timedelta(days=1)


def occ(tid, k=1, nominal=W49 + 2 * D, ws=None, we=None, est=1.0, craft="MECH"):
    return Occurrence(tid, k, nominal, ws or W49, we or W49 + 6 * D, craft, est)


def cap(*hours, craft="MECH"):
    return {(W49 + timedelta(days=7 * i), craft): h for i, h in enumerate(hours)}


def run_level(occs, capacity):
    return level(occs, capacity, TODAY, 4)


def sample_result():
    dues, _ = analyze(load(SAMPLES), TODAY)
    return level(occurrences(dues, TODAY, 12), load(SAMPLES).capacity, TODAY, 12)


class LevelTests(unittest.TestCase):
    def test_sort_order(self):
        we = W49 + 2 * D
        occs = [occ("B", 1, we=we, est=1), occ("A", 2, we=we, est=1), occ("A", 1, we=we, est=1),
                occ("C", 1, we=we, est=5), occ("Z", 1, we=W49 + 3 * D, est=9)]
        r = run_level(occs, cap(100))
        self.assertEqual([(p.occ.task_id, p.occ.occurrence) for p in r.placements],
                         [("C", 1), ("A", 1), ("A", 2), ("B", 1), ("Z", 1)])

    def test_lowest_ratio_wins(self):
        o = occ("A", ws=W49 + 5 * D, we=W50 + 2 * D, nominal=W49 + 5 * D, est=10)
        r = run_level([o], cap(40, 100))
        self.assertEqual(r.placements[0].week_chosen, W50)  # 0.10 beats 0.25

    def test_tie_goes_to_nominal_week(self):
        o = occ("A", ws=W49 + 5 * D, we=W50 + 2 * D, nominal=W50 + D, est=10)
        r = run_level([o], cap(40, 40))
        self.assertEqual(r.placements[0].week_chosen, W50)  # tie: nominal week, not the earlier
        o = occ("A", ws=W49 + 5 * D, we=W50 + 2 * D, nominal=W49 + 6 * D, est=10)
        self.assertEqual(run_level([o], cap(40, 40)).placements[0].week_chosen, W49)

    def test_zero_capacity_week_skipped(self):
        o = occ("A", ws=W49 + 5 * D, we=W50 + 2 * D, nominal=W49 + 5 * D, est=2)
        r = run_level([o], cap(0, 40))
        self.assertEqual((r.placements[0].week_chosen, r.placements[0].flag), (W50, ""))

    def test_pm020_fallback_to_lowest_load(self):
        a = occ("A", ws=W49, we=W49 + 3 * D, est=5)  # fills W49 a little
        b = occ("B", ws=W49 + 5 * D, we=W50 + 2 * D, nominal=W49 + 5 * D, est=50)
        r = run_level([a, b], cap(40, 40))
        placed = {p.occ.task_id: p for p in r.placements}
        self.assertEqual((placed["B"].week_chosen, placed["B"].flag), (W50, "PM020"))
        self.assertEqual([f.code for f in r.findings], ["PM020"])
        self.assertIn("2026-W50", r.findings[0].message)

    def test_pm021_window_outside_horizon(self):
        o = occ("A", nominal=date(2026, 11, 3), ws=date(2026, 11, 1), we=date(2026, 11, 5))
        r = run_level([o], cap(40))
        p = r.placements[0]
        self.assertEqual((p.flag, p.week_chosen, p.scheduled), ("PM021", W49, W49))
        self.assertIn("PM021", [f.code for f in r.findings])

    def test_load_before_and_after_sums_equal(self):
        r = sample_result()
        for craft in r.crafts:
            self.assertAlmostEqual(sum(r.before[craft]), sum(r.after[craft]))
        total = sum(p.occ.est_hours for p in r.placements)
        self.assertAlmostEqual(total, sum(sum(v) for v in r.after.values()))

    def test_peak_to_average_falls_on_sample(self):
        r = sample_result()
        for craft in r.crafts:
            pb, pa, rb, ra = r.stats(craft)
            self.assertLess(pa, pb, craft)
            self.assertLess(ra, rb, craft)

    def test_deterministic_schedule_csv(self):
        dues, _ = analyze(load(SAMPLES), TODAY)
        occs = occurrences(dues, TODAY, 12)
        capacity = load(SAMPLES).capacity
        first = report.csv_text(report.SCHEDULE_COLS,
                                report.schedule_records(level(occs, capacity, TODAY, 12)))
        shuffled = list(occs)
        random.Random(1).shuffle(shuffled)
        second = report.csv_text(report.SCHEDULE_COLS,
                                 report.schedule_records(level(shuffled, capacity, TODAY, 12)))
        self.assertEqual(first, second)

    def test_no_move_outside_window_on_sample(self):
        for p in sample_result().placements:
            self.assertTrue(p.occ.window_start <= p.scheduled <= p.occ.window_end, p.occ)


if __name__ == "__main__":
    unittest.main()
