"""Greedy leveling per craft by ISO week (rules 6 to 10)."""
from dataclasses import dataclass
from datetime import timedelta

from .model import Finding, iso_week, monday
from .occur import horizon

EPS = 1e-9


@dataclass(frozen=True)
class Placement:
    occ: object
    week_nominal: object  # Monday of the week used as "before"
    week_chosen: object  # Monday of the chosen week
    scheduled: object  # schedule date
    shift_days: int
    flag: str  # "", "PM020" or "PM021"


@dataclass
class Result:
    weeks: list  # Mondays of the horizon
    crafts: list
    placements: list
    before: dict  # craft -> list of hours per week
    after: dict
    capacity: dict
    findings: list

    def stats(self, craft):
        """Return (peak before, peak after, ratio before, ratio after)."""
        peaks, ratios = [], []
        for loads in (self.before[craft], self.after[craft]):
            peak, mean = max(loads), sum(loads) / len(loads)
            peaks.append(peak)
            ratios.append(round(peak / mean, 2) if mean > 0 else 0.0)
        return peaks[0], peaks[1], ratios[0], ratios[1]


def _candidates(occ, hs, he):
    last = monday(he)
    weeks, w = [], monday(occ.window_start)
    while w <= occ.window_end:
        if hs <= w <= last:
            weeks.append(w)
        w += timedelta(days=7)
    return weeks


def level(occs, capacity, today, n_weeks):
    hs, he = horizon(today, n_weeks)
    weeks = [hs + timedelta(days=7 * i) for i in range(n_weeks)]
    crafts = sorted({o.craft for o in occs})
    load = {(c, w): 0.0 for c in crafts for w in weeks}
    before = {(c, w): 0.0 for c in crafts for w in weeks}
    placements, findings = [], []
    order = sorted(occs, key=lambda o: (o.craft, o.window_end, -o.est_hours, o.task_id, o.occurrence))
    for occ in order:
        c = occ.craft
        week_nom = monday(min(max(occ.nominal, hs), he))
        before[(c, week_nom)] += occ.est_hours
        cands = _candidates(occ, hs, he)
        flag = ""
        if not cands:
            flag = "PM021"
            chosen = hs if occ.window_end < hs else monday(he)
        else:
            def cap(w):
                return capacity.get((w, c), 0.0)
            fits = [w for w in cands
                    if cap(w) > 0 and load[(c, w)] + occ.est_hours <= cap(w) + EPS]
            if fits:
                chosen = min(fits, key=lambda w: (
                    round((load[(c, w)] + occ.est_hours) / cap(w), 9), w != week_nom, w))
            else:
                chosen = min(cands, key=lambda w: (round(load[(c, w)], 9), w))
                flag = "PM020"
        load[(c, chosen)] += occ.est_hours
        if flag == "PM021":
            sched = chosen
            findings.append(Finding(
                "PM021", "warning",
                f"{occ.task_id} occurrence {occ.occurrence}: window {occ.window_start}.."
                f"{occ.window_end} is outside the horizon, placed in {iso_week(chosen)}"))
        else:
            sched = min(max(chosen, occ.window_start), occ.window_end)
        placements.append(Placement(occ, week_nom, chosen, sched, (sched - occ.nominal).days, flag))
    for c in crafts:
        for w in weeks:
            cap = capacity.get((w, c), 0.0)
            if load[(c, w)] > cap + EPS:
                findings.append(Finding(
                    "PM020", "warning",
                    f"{c} week {iso_week(w)}: load {load[(c, w)]:.2f} h is over capacity {cap:.2f} h"))
    return Result(
        weeks, crafts, placements,
        {c: [before[(c, w)] for w in weeks] for c in crafts},
        {c: [load[(c, w)] for w in weeks] for c in crafts},
        {c: [capacity.get((w, c), 0.0) for w in weeks] for c in crafts},
        findings)
