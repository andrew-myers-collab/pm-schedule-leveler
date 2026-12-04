# pm-schedule-leveler

[![ci](https://github.com/andrew-myers-collab/pm-schedule-leveler/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/pm-schedule-leveler/actions/workflows/ci.yml)

Preventive maintenance (PM) tasks fall due by calendar or by run hours, so the weekly work load jumps up and down. Some weeks need more craft hours than exist, and other weeks are empty. This tool calculates the next due date and tolerance window of each PM task from calendar intervals and run-hour meter readings. It moves each occurrence to the least-loaded week inside its window, and prints the leveled schedule plus overdue and upcoming reports. Python 3, standard library only.

## Quick start

```
python demo.py
python -m pmlevel level --data samples/plant --today 2026-12-01 --weeks 12
python -m unittest discover -s tests -t .
```

Commands (all take `--data DIR`, `--today YYYY-MM-DD`, `--format text|json|csv`):

| Command | What it does | Exit code |
|---|---|---|
| `due` | One row per task: basis, nominal due, window, status | 0 |
| `overdue` | Late tasks, oldest first, with `days_late` (today minus nominal due) | 1 if any late, else 0 |
| `upcoming [--days N]` | Occurrences with nominal due in [today, today + N] (default 30) | 0 |
| `level [--weeks N] [--out schedule.csv]` | Load table per craft and week, peaks, findings (default 12 weeks) | 1 if PM020 or PM021 |
| `check` | Data findings only | 0 |

Input errors (PM001 to PM004) print to stderr and exit 2. In `csv` format the findings go to stderr so stdout stays a clean table. Without `--today` the system date is used. The demo runs with a fixed date, so its output is the same on every run.

## Input files

All four files are in the folder given by `--data`. Dates are `YYYY-MM-DD`.

- `assets.csv`: `asset_id,name,default_rate_h_per_day` (rate is optional, 0 or more).
- `meters.csv`: `asset_id,date,reading` (cumulative hours).
- `tasks.csv`: `task_id,asset_id,description,craft,est_hours,interval_days,interval_hours,tol_pct,last_done_date,last_done_meter`. Set `interval_days`, `interval_hours`, or both (whichever comes first). `tol_pct` defaults to 10. `last_done_meter` is required with `interval_hours`. `last_done_date` is always required.
- `capacity.csv`: `week_start,craft,hours`. `week_start` is a Monday. A craft with no row for a week has capacity 0. Duplicate rows for one craft and week add up.

```
task_id,asset_id,description,craft,est_hours,interval_days,interval_hours,tol_pct,last_done_date,last_done_meter
PM-001,DEMO-PUMP-01,Lubricate bearings,MECH,1.5,30,,10,2026-11-01,
PM-002,DEMO-COMP-02,Change oil filter,MECH,2.0,,500,10,2026-10-20,1200
```

## Due date rules

1. Calendar: `due = last_done_date + interval_days`. `tol_days = max(1, floor(interval_days x tol_pct / 100 + 0.5))`.
2. Run rate: use the readings of the asset from the last 30 days up to today (at least 2, on different dates): `rate = (last - first) / days between`. Otherwise use `default_rate_h_per_day`. Otherwise PM030 and the meter basis is skipped. A reading lower than the one before it (PM005) ends the series: only the readings from the drop onward count.
3. Meter: `due_meter = last_done_meter + interval_hours`. `remaining = due_meter - latest reading`. `due = latest reading date + ceil(remaining / rate)` days (negative remaining gives a past date). `tol_days = max(1, floor(interval_hours x tol_pct / 100 / rate + 0.5))`. An asset with no readings at all uses `last_done_date` and `last_done_meter` as the starting point.
4. Both: compute both and use the earlier due date. A tie uses calendar. Window = `[due - tol_days, due + tol_days]`. `basis` is `calendar`, `meter`, `both:calendar` or `both:meter`.
5. Status on `--today`: `overdue` if today is after the window end. `due` if today is inside the window. `upcoming` if due is within 30 days. Otherwise `planned`.

Worked example, today 2026-12-01 (this is `test_worked_example`):

- PM-001: due 2026-12-01, tolerance 3 days, window 2026-11-28 to 2026-12-04, status `due`.
- PM-002: readings 2026-11-21 = 1440 and 2026-12-01 = 1600 give a rate of 16.0 h/day. Remaining is 1700 - 1600 = 100 h. 100 / 16 = 6.25, rounded up to 7 days, so due 2026-12-08. Tolerance is floor(50 / 16 + 0.5) = 3 days. Window 2026-12-05 to 2026-12-11, which touches weeks 2026-W49 and 2026-W50.

## Leveling

The horizon is N ISO weeks from the week of today. Occurrence 1 uses the due date from rule 4. Each next occurrence adds `interval_days` (calendar basis) or `ceil(interval_hours / rate)` days (meter basis) to the nominal due date, with the same tolerance. An overdue occurrence 1 has the window `[today, today]`. Occurrences with a nominal date after the horizon end are dropped.

6. Per craft, sort by window end, then `est_hours` high to low, then `task_id`, then occurrence number.
7. Candidate weeks are the ISO weeks that touch the window and lie inside the horizon. Choose the week where `load + est_hours <= capacity` with the lowest `(load + est_hours) / capacity`. Ties go to the week of the nominal due date, then to the earlier week.
8. If no candidate fits, use the candidate week with the lowest load (ties: earlier) and flag PM020.
9. The schedule date is the Monday of the chosen week, clipped into the window. `shift_days` is the schedule date minus the nominal due date. If the window is outside the horizon start, the occurrence goes to the first horizon week and gets PM021.
10. "Before" load is the est hours in the week of the nominal due date (clamped into the horizon). Peak is the highest weekly load in the horizon. Peak-to-average is the peak divided by the mean weekly load, to 2 decimals.

The algorithm is greedy. It places one occurrence at a time and never goes back, so the result is not optimal. It does not move an occurrence outside its window to save load. It flags PM020 instead.

## Findings

| Code | Severity | Meaning |
|---|---|---|
| PM001 | error | Missing file or column, bad number or date |
| PM002 | error | Duplicate `task_id` or unknown `asset_id` |
| PM003 | error | No interval, interval 0 or less, or `interval_hours` without `last_done_meter` |
| PM004 | error | `week_start` is not a Monday |
| PM005 | warning | Meter reading lower than the one before (reset or entry error) |
| PM010 | warning | Task overdue (one per task) |
| PM020 | warning | Week over capacity after leveling (one per craft and week) |
| PM021 | warning | Occurrence placed outside its window |
| PM030 | warning | No run rate for a meter task. Calendar basis is used if set, else the task is left out |

Expected findings on the sample plant (today 2026-12-01): one PM005 (`DEMO-COMP-02`), three PM010 (`PM-021`, `PM-026`, `PM-039`), one PM020 (`ELEC` week 2026-W51), one PM030 (`PM-020`).

## Sample output

`python -m pmlevel level --data samples/plant --today 2026-12-01 --weeks 12` (first craft table, then the rest of the output):

```
Craft ELEC
week      before  after  capacity
2026-W49  3.00    8.50   40.00
2026-W50  4.00    8.50   40.00
2026-W51  76.50   64.50  40.00
2026-W52  4.50    4.50   40.00
2026-W53  6.00    6.50   40.00
2027-W01  2.50    4.00   40.00
2027-W02  10.50   6.00   40.00
2027-W03  2.50    7.00   40.00
2027-W04  6.00    6.00   40.00
2027-W05  2.50    2.50   40.00
2027-W06  10.50   6.00   40.00
2027-W07  3.00    7.50   40.00

(LUBE and MECH tables follow in the same form.)

ELEC peak 76.50 -> 64.50 h, peak/avg 6.98 -> 5.89
LUBE peak 32.50 -> 16.50 h, peak/avg 3.42 -> 1.74
MECH peak 45.00 -> 28.00 h, peak/avg 2.88 -> 1.79

Findings (6)
PM005 warning: DEMO-COMP-02: reading 24.8 on 2026-09-23 is lower than 2443.7 on 2026-09-22
PM010 warning: PM-021: overdue, nominal due 2026-11-19, 12 days late
PM010 warning: PM-026: overdue, nominal due 2026-11-11, 20 days late
PM010 warning: PM-039: overdue, nominal due 2026-11-19, 12 days late
PM020 warning: ELEC week 2026-W51: load 64.50 h is over capacity 40.00 h
PM030 warning: PM-020: no run rate for DEMO-FILL-11, meter basis skipped; task left out
```

The exit code is 1 because of the planted PM020: three 20 h `ELEC` tasks have a window of one day each and all fall in week 2026-W51, so no leveling can fit them in 40 h. In the ELEC table the planted week stays over capacity. The peak falls only because a flexible task moves out.

`python -m pmlevel overdue --data samples/plant --today 2026-12-01`:

```
task_id  asset_id       basis     nominal_due  window_start  window_end  status   est_hours  craft  days_late
PM-026   DEMO-PRESS-07  calendar  2026-11-11   2026-11-08    2026-11-14  overdue  1.50       MECH   20
PM-021   DEMO-PACK-10   calendar  2026-11-19   2026-11-16    2026-11-22  overdue  2.00       LUBE   12
PM-039   DEMO-LIFT-09   calendar  2026-11-19   2026-11-18    2026-11-20  overdue  1.00       ELEC   12
```

## Design notes

- ISO weeks: capacity is planned by week, and ISO 8601 weeks (Monday start, `date.isocalendar`) have no gap at a year end. 2026-12-28 is 2026-W53.
- Fixed nominal dates: occurrence k+1 is based on the nominal date of occurrence k, not on where leveling put occurrence k. A shift of one occurrence does not move the later ones, so the schedule does not drift.
- Per craft: each craft has its own capacity row, so a MECH week does not borrow hours from ELEC. Leveling runs once per craft.
- Greedy order by window end: the tightest windows go first and the flexible tasks fill the gaps.
- Float safety: rounding is done on values rounded to 9 decimals before `floor` and `ceil`, so 6.25 and 7.0000000001 do not flip results.
- Standard library only. Tests compare text, not bytes, so CRLF checkouts on Windows pass.

## Limits

Out of scope: CMMS connection or work order creation; daily or shift-level scheduling; person names, skills matrix or crew assignment; condition-based triggers (vibration, oil analysis); interval optimization from failure data; shutdown or outage grouping of tasks; parts and material planning; multi-site; calendar file (.ics) export; SVG or HTML charts; holidays.

The tool levels the tasks it is given. It does not prove the schedule is optimal and it does not prevent failures. A human reviews the output before use.

Terms follow EN 13306:2017 (preventive maintenance, scheduled maintenance, overdue). ISO 55000:2024 is context only. Dates and week numbers follow ISO 8601-1:2019.

All data is synthetic.
