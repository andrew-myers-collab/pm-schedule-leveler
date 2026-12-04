import unittest
from datetime import date, timedelta

from pmlevel.due import analyze, asset_rates, status_of
from pmlevel.readers import load
from tests.helpers import TODAY, make_dir

TASK_HDR = "{},{},x,MECH,1,{},{},10,{},{}"


def due_of(tmp, today=TODAY):
    dues, findings = analyze(load(tmp.name), today)
    return {d.task.task_id: d for d in dues}, findings


def task(tid, asset, days="", hours="", done="2026-11-20", meter="", tol=10):
    return f"{tid},{asset},x,MECH,1,{days},{hours},{tol},{done},{meter}"


class DueTests(unittest.TestCase):
    def test_worked_example(self):
        dues, _ = due_of(make_dir())
        a, b = dues["PM-001"], dues["PM-002"]
        self.assertEqual((a.nominal, a.tol_days, a.status, a.basis),
                         (date(2026, 12, 1), 3, "due", "calendar"))
        self.assertEqual((a.window_start, a.window_end), (date(2026, 11, 28), date(2026, 12, 4)))
        rates, _ = asset_rates(load(make_dir().name), TODAY)
        self.assertEqual(rates["DEMO-COMP-02"].rate, 16.0)
        self.assertEqual((b.nominal, b.tol_days, b.basis), (date(2026, 12, 8), 3, "meter"))
        self.assertEqual((b.window_start, b.window_end), (date(2026, 12, 5), date(2026, 12, 11)))

    def test_tol_minimum_one_day(self):
        tmp = make_dir(tasks=[task("PM-001", "DEMO-PUMP-01", days=7, tol=5)])
        d = due_of(tmp)[0]["PM-001"]
        self.assertEqual(d.tol_days, 1)  # 7 x 5 / 100 + 0.5 rounds down to 0

    def test_rate_from_readings_last_30_days(self):
        meters = ["DEMO-PUMP-01,2026-10-20,0", "DEMO-PUMP-01,2026-11-01,100",
                  "DEMO-PUMP-01,2026-12-01,400"]
        rates, _ = asset_rates(load(make_dir(meters=meters).name), TODAY)
        self.assertEqual(rates["DEMO-PUMP-01"].rate, 10.0)  # (400 - 100) / 30 days
        self.assertEqual(rates["DEMO-PUMP-01"].source, "readings")

    def test_default_rate(self):
        assets = ["DEMO-PUMP-01,Pump,10"]
        tasks = [task("PM-001", "DEMO-PUMP-01", hours=500, meter=0)]
        tmp = make_dir(assets=assets, meters=[], tasks=tasks)
        d = due_of(tmp)[0]["PM-001"]
        self.assertEqual(d.nominal, date(2026, 11, 20) + timedelta(days=50))

    def test_pm030_no_rate(self):
        tasks = [task("PM-001", "DEMO-PUMP-01", hours=500, meter=0),
                 task("PM-002", "DEMO-PUMP-01", days=30, hours=500, meter=0)]
        dues, findings = due_of(make_dir(meters=[], tasks=tasks))
        self.assertNotIn("PM-001", dues)  # meter only: left out
        self.assertEqual(dues["PM-002"].basis, "calendar")  # calendar used
        self.assertEqual([f.code for f in findings].count("PM030"), 2)

    def test_pm005_meter_reset(self):
        meters = ["DEMO-PUMP-01,2026-11-25,100", "DEMO-PUMP-01,2026-11-26,200",
                  "DEMO-PUMP-01,2026-11-27,50", "DEMO-PUMP-01,2026-11-30,80",
                  "DEMO-PUMP-01,2026-12-01,90"]
        rates, findings = asset_rates(load(make_dir(meters=meters).name), TODAY)
        self.assertEqual([f.code for f in findings], ["PM005"])
        self.assertEqual(rates["DEMO-PUMP-01"].rate, 10.0)  # (90 - 50) / 4 days

    def test_both_basis_picks_earlier_and_tie_uses_calendar(self):
        assets = ["DEMO-PUMP-01,Pump,10"]  # meter due 2027-01-09 (50 days after 2026-11-20)
        tasks = [task("PM-001", "DEMO-PUMP-01", days=30, hours=500, meter=0),
                 task("PM-002", "DEMO-PUMP-01", days=90, hours=500, meter=0),
                 task("PM-003", "DEMO-PUMP-01", days=50, hours=500, meter=0)]
        dues, _ = due_of(make_dir(assets=assets, meters=[], tasks=tasks))
        self.assertEqual(dues["PM-001"].basis, "both:calendar")
        self.assertEqual(dues["PM-002"].basis, "both:meter")
        self.assertEqual(dues["PM-002"].nominal, date(2027, 1, 9))
        self.assertEqual(dues["PM-003"].basis, "both:calendar")
        self.assertEqual(dues["PM-003"].nominal, date(2027, 1, 9))

    def test_negative_remaining_gives_past_date(self):
        meters = ["DEMO-PUMP-01,2026-11-21,910", "DEMO-PUMP-01,2026-12-01,1010"]
        tasks = [task("PM-001", "DEMO-PUMP-01", hours=100, meter=900)]
        d = due_of(make_dir(meters=meters, tasks=tasks))[0]["PM-001"]
        self.assertEqual(d.nominal, date(2026, 11, 30))  # remaining -10 h at 10 h/day

    def test_status_boundaries(self):
        t = date(2026, 12, 1)
        day = timedelta(days=1)
        self.assertEqual(status_of(t, t - 3 * day, t, t - 1 * day), "due")  # window end is today
        self.assertEqual(status_of(t, t - 4 * day, t - day, t - 2 * day), "overdue")
        self.assertEqual(status_of(t, t + 27 * day, t + 33 * day, t + 30 * day), "upcoming")
        self.assertEqual(status_of(t, t + 28 * day, t + 34 * day, t + 31 * day), "planned")


if __name__ == "__main__":
    unittest.main()
