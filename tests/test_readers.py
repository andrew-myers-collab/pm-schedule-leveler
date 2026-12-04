import unittest

from pmlevel.model import InputError
from pmlevel.readers import load
from tests.helpers import SAMPLES, TASKS, make_dir


def codes(tmp):
    with unittest.TestCase().assertRaises(InputError) as cm:
        load(tmp.name)
    return sorted({f.code for f in cm.exception.findings}), cm.exception.findings


class ReaderTests(unittest.TestCase):
    def test_read_all_four(self):
        data = load(SAMPLES)
        self.assertEqual(len(data.assets), 12)
        self.assertEqual(len(data.tasks), 40)
        self.assertEqual(len(data.readings), 11 * 90)
        self.assertEqual(len(data.capacity), 48)

    def test_pm001_bad_date(self):
        tmp = make_dir(meters=["DEMO-COMP-02,2026-13-45,1440"])
        found, _ = codes(tmp)
        self.assertEqual(found, ["PM001"])

    def test_pm001_missing_file(self):
        found, _ = codes(make_dir(skip=("capacity.csv",)))
        self.assertEqual(found, ["PM001"])

    def test_pm002_unknown_asset(self):
        tmp = make_dir(tasks=["PM-009,DEMO-NONE-99,x,MECH,1,30,,10,2026-11-01,"])
        found, findings = codes(tmp)
        self.assertEqual(found, ["PM002"])
        self.assertIn("DEMO-NONE-99", findings[0].message)

    def test_pm002_duplicate_task(self):
        found, _ = codes(make_dir(tasks=[TASKS[0], TASKS[0]]))
        self.assertEqual(found, ["PM002"])

    def test_pm003_cases(self):
        bad = [
            "PM-010,DEMO-PUMP-01,x,MECH,1,,,10,2026-11-01,",  # no interval
            "PM-011,DEMO-PUMP-01,x,MECH,1,0,,10,2026-11-01,",  # interval 0
            "PM-012,DEMO-PUMP-01,x,MECH,1,,-5,10,2026-11-01,3",  # interval < 0
            "PM-013,DEMO-PUMP-01,x,MECH,1,,500,10,2026-11-01,",  # no last_done_meter
        ]
        found, findings = codes(make_dir(tasks=bad))
        self.assertEqual(found, ["PM003"])
        self.assertEqual(len(findings), 4)

    def test_pm004_not_monday(self):
        found, _ = codes(make_dir(capacity=["2026-12-02,MECH,40"]))
        self.assertEqual(found, ["PM004"])


if __name__ == "__main__":
    unittest.main()
