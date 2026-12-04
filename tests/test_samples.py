import tempfile
import unittest
from pathlib import Path

from tools import gen_samples
from tests.helpers import SAMPLES, TODAY, run


class SampleTests(unittest.TestCase):
    def test_samples_expected(self):
        code, out, _ = run("level", "--data", SAMPLES, "--today", TODAY, "--weeks", 12)
        self.assertEqual(code, 1)
        expected = [
            "ELEC peak 76.50 -> 64.50 h, peak/avg 6.98 -> 5.89",
            "LUBE peak 32.50 -> 16.50 h, peak/avg 3.42 -> 1.74",
            "MECH peak 45.00 -> 28.00 h, peak/avg 2.88 -> 1.79",
        ]
        for line in expected:
            self.assertIn(line, out)
        findings = [l.split(":")[0] for l in out.split("Findings")[1].splitlines()[1:]]
        self.assertEqual(findings, ["PM005 warning", "PM010 warning", "PM010 warning",
                                    "PM010 warning", "PM020 warning", "PM030 warning"])
        self.assertIn("PM020 warning: ELEC week 2026-W51", out)

    def test_generator_reproduces_committed_samples(self):
        with tempfile.TemporaryDirectory() as tmp:
            gen_samples.main(tmp)
            for f in sorted(SAMPLES.glob("*.csv")):
                self.assertEqual(f.read_text(encoding="utf-8"),
                                 (Path(tmp) / f.name).read_text(encoding="utf-8"), f.name)


if __name__ == "__main__":
    unittest.main()
