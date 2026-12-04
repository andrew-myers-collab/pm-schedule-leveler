import unittest
from datetime import date, timedelta

from pmlevel.due import analyze
from pmlevel.model import iso_week
from pmlevel.occur import horizon, occurrences
from pmlevel.readers import load
from tests.helpers import TODAY, make_dir


def occs_of(tmp, weeks=12):
    dues, _ = analyze(load(tmp.name), TODAY)
    return occurrences(dues, TODAY, weeks)


class OccurrenceTests(unittest.TestCase):
    def test_calendar_repeats(self):
        o = [x for x in occs_of(make_dir()) if x.task_id == "PM-001"]
        self.assertEqual([x.nominal for x in o],
                         [date(2026, 12, 1), date(2026, 12, 31), date(2027, 1, 30)])
        self.assertEqual([x.occurrence for x in o], [1, 2, 3])

    def test_meter_repeats(self):
        o = [x for x in occs_of(make_dir()) if x.task_id == "PM-002"]
        # step = ceil(500 / 16) = 32 days
        self.assertEqual([x.nominal for x in o],
                         [date(2026, 12, 8), date(2027, 1, 9), date(2027, 2, 10)])
        self.assertEqual(o[1].window_start, date(2027, 1, 6))  # same tol of 3 days

    def test_horizon_cut(self):
        start, end = horizon(TODAY, 2)
        self.assertEqual((start, end), (date(2026, 11, 30), date(2026, 12, 13)))
        o = occs_of(make_dir(), weeks=2)
        self.assertEqual(len(o), 2)
        self.assertTrue(all(x.nominal <= end for x in o))

    def test_overdue_window_is_today(self):
        tasks = ["PM-001,DEMO-PUMP-01,x,MECH,1,30,,10,2026-10-01,"]
        o = occs_of(make_dir(tasks=tasks))
        self.assertEqual((o[0].nominal, o[0].window_start, o[0].window_end),
                         (date(2026, 10, 31), TODAY, TODAY))
        self.assertEqual((o[1].window_start, o[1].window_end),
                         (date(2026, 11, 27), date(2026, 12, 3)))

    def test_iso_week_at_year_end(self):
        self.assertEqual(iso_week(date(2026, 12, 28)), "2026-W53")
        self.assertEqual(iso_week(date(2027, 1, 3)), "2026-W53")
        self.assertEqual(iso_week(date(2027, 1, 4)), "2027-W01")
        self.assertEqual(horizon(date(2026, 12, 30), 1)[0], date(2026, 12, 28))


if __name__ == "__main__":
    unittest.main()
