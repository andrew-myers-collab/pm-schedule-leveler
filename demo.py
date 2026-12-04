"""Run the three demo commands on the sample plant."""
import sys

from pmlevel.cli import main

DATA = ["--data", "samples/plant", "--today", "2026-12-01"]

for cmd in (["level", "--weeks", "12"], ["overdue"], ["upcoming", "--days", "14"]):
    print("$ python -m pmlevel " + " ".join(cmd + DATA) + "\n")
    code = main(cmd + DATA)
    print(f"\n(exit {code})\n")
sys.exit(0)
