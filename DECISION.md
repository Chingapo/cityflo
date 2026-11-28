# Route lateness — week of 3–9 Aug 2026

**For:** Priya, Ops Lead (Mumbai North) · Friday regional review
**Source:** `trips.csv` (5,292 rows, 40 routes), computed by the `cityflo-lateness` MCP server with default settings.

## The verdict

**5 routes were late this week. The worst three are R-14, R-33 and R-26.**

| Rank | Route | Verdict | Trips late (>5 min) | Median lateness | Median min late, when late |
|---|---|---|---|---|---|
| 1 | **R-14** | LATE | 72% (85 of 118) | +8 | 10 |
| 2 | **R-33** | LATE | 47% (49 of 104) | +5 | 8 |
| 3 | **R-26** | LATE | 43% (44 of 103) | +4 | 8 |
| 4 | R-37 | LATE | 40% (42 of 105) | +4 | 8 |
| 5 | R-31 | LATE | 33% (37 of 112) | +4 | 7 |

**Every other route is on time** (share of trips late, worst first):
R-17 28% · R-35 24% ⚠ · R-34 23% · R-09 23% · R-27 22% · R-07 22% · R-40 22% · R-15 21% · R-21 21% ·
R-18 21% · R-08 21% · R-03 20% · R-05 19% · R-19 18% · R-11 17% · R-20 17% · R-38 16% · R-39 16% ·
R-22 16% · R-32 16% · R-25 15% · R-02 14% · R-10 14% · R-12 13% · R-24 11% · R-28 10% · R-36 10% ·
R-04 10% · R-01 9% · R-30 8% · R-23 6% · R-13 6% · R-06 5% · R-16 5% · R-29 4%

**⚠ Incident, reported separately:** R-35 on Wed 5 Aug. All 19 trips were late, by 36–61 min (median 52),
975 trip-minutes in total. R-35 is on time for the week; that day goes to the refund queue.

Fleet baseline: 18.7% of all trips were more than 5 min late. No route lost more than 10% of its rows to cleaning.

---

## The calls, and how to defend them

### 1. What "late" means — the 5 min / 30% pair

- **Rule:** lateness = (actual arrival − scheduled departure) − `scheduled_runtime_min` from the export.
  A trip is late if lateness > 5 min. A route is LATE if ≥ 30% of its trips are late.
  The two numbers are one choice: 5 min is above typical lateness (median +2 fleet-wide), and 30% is
  about 1.6× the fleet's 18.7% at that threshold.
- **Breaks on:** R-17. 28% late (41 of 147) is clearly above normal, and it is cleared — 4 more late trips
  would flag it. On the other side, R-31 is flagged at 33% and is 4 late trips from being cleared.
- **Cost, and who pays:** R-31's depot head loses the on-time incentive 3 points over the line. R-17's riders
  had 41 late trips and their route is called on time. At a 25% cut-off R-17's depot head pays instead.
- **Why not the mean:** one bad day moves it. R-35's mean ranks it 2nd for the week; its share late ranks it 7th.
- **What would change it:** the fleet share late going above **25%** (`fleet_bad_week_flag`). Then the whole fleet
  had a bad week and the pair is re-set. Separately, R-17 above 30% again next week makes it a pattern, not noise.
- **Sensitivity:** lateness is recorded in whole minutes, so 1 minute of threshold moves many trips at once:
  | Threshold | Fleet late | LATE routes | Worst three |
  |---|---|---|---|
  | 4 min | 25% | 8 (adds R-17, R-40, R-05) | R-14, R-33, R-26 |
  | **5 min** | **19%** | **5** | **R-14, R-33, R-26** |
  | 6 min | 13% | 3 (R-37 at 29%, R-31 at 21% cleared) | R-14, R-33, R-26 |
  | 7 min | 9% | 2 (R-26 at 22% cleared) | R-14, R-33, R-26 |

  The verdict count moves; the worst three do not.

### 2. The worst three, by share of trips late

- **Rule:** rank by share of trips late; ties by median lateness, then route id. Riders feel how often they wait,
  so frequency ranks first. The median is the backup check, not the ranking.
- **The tie-break:** the median cannot separate #3 — R-26, R-37 and R-31 all sit at +4. Share late does:

  | Route | Trips late | Share late | Median lateness | Rows dropped | Late trips from swapping with the next route |
  |---|---|---|---|---|---|
  | R-26 (#3) | 44 of 103 | 42.7% | +4 | 2 | 3 fewer → 39.8%, behind R-37 |
  | R-37 (#4) | 42 of 105 | 40.0% | +4 | 0 | 3 more → 42.9%, ahead of R-26 |
  | R-31 (#5) | 37 of 112 | 33.0% | +4 | 0 | not close (8+ trips) |

  R-26's 2 dropped rows (T1-03297, T1-03377) cannot flip it: counted as on-time trips it is 44 of 105 = 41.9%,
  still ahead. #3 holds at every threshold from 4 to 7 min (call 1).
- **Breaks on:** R-26 vs R-37, about 3 trips apart in a week of ~105 each.
- **Cost, and who pays:** R-26's depot head is named in the worst three; R-37's, nearly as late, is in the LATE group
  but not named. If #3 is wrong, the review leans on the wrong depot.
- **What would change it:** 3 of R-26's late trips proving to be bad data, or 3 more of R-37's — #3 swaps.
- **Least sure of:** this call. #1 and #2 are far apart; #3 is decided by about 3 trips.

### 3. REC-114 is not applied

- **Rule:** every route, including R-14, is measured against the export's `scheduled_runtime_min`.
  `vehicle_series` holds only the last two digits ("14" could be a 414 or a 114), so the data cannot say which
  trips are 4xx. A directive that cannot be applied correctly is not applied silently.
- **Breaks on:** R-14. If its buses are 4xx, REC-114 gives it 53 min from 5 Aug. That is ~8 min more than
  its trips' average planned runtime (45.2), which is almost exactly R-14's typical lateness (+8).
- **Cost, and who pays:** R-14's depot head is ranked 1st at 72%. With REC-114 it would be 2nd at 43%
  (51 of 118) — still LATE, still worst three. The review's existing numbers will not match ours for R-14.
- **What would change it:** ops confirming R-14 runs 4xx buses. Then run with `rec114_routes=["R-14"]`:
  worst three become **R-33, R-14, R-26** — same three routes, new order. Adding R-27 as well
  (its `schedule_v2` row says "no change", but a flat 45 min differs from its per-trip runtimes) moves R-27 from 10th
  to 2nd and makes the worst three R-33, R-27, R-14.

### 4. R-35's Wednesday is kept and flagged

- **Rule:** keep a route-day unless there is evidence it is bad data. Report a whole-day spike as an incident.
- **Breaks on:** T1-04505 – T1-04523 (R-35, 5 Aug). A clock ~50 min off would add 50 to every trip; subtract ~50
  and the day looks like a normal R-35 day (median +2, range −14 to +11). The data cannot tell a real delay from
  a broken clock. (The day's spread is nearly double a normal day's, 7.1 vs 3.9, which leans slightly towards real.)
- **Cost, and who pays:** the depot head pays nothing — R-35 is on time with or without the day (24% vs 12%).
  If the clock was broken, refunds are paid for delays that did not happen. If it was real and hidden, riders who
  waited ~52 min are not refunded. Hiding it is worse than showing it.
- **What would change it:** device logs or ops confirming R-35's clock was off on 5 Aug. Then exclude the day
  (`exclude_route_days=["R-35:2026-08-05"]`) and drop the incident.

### 5. Cleaning: 43 rows dropped, 1 corrected

| Rule | Rows | Example ids | Why |
|---|---|---|---|
| Arrival not a valid time | 24 dropped | T1-00136, T1-02034 | All read `08:60`. As 09:00 they give lateness −807 to +116; none plausible. A placeholder, not a time. |
| Arrival before departure | 18 dropped | T1-00361, T1-00392 | All exactly 5 min before departure, across 15 routes and all days. Real arrival is not in the row. |
| Exact repeat (route + departure + arrival) | 1 dropped | T1-03237 | Keep the first copy. |
| Offset not +05:30 | 1 corrected | T1-02864 | `+00:00` converted to IST gives −2 min: a normal trip. |

- **Breaks on:** the timezone rule rests on one row. The 4 trips that finished in under 25 min
  (T1-00931, T1-02023, T1-04673, T1-04911) were kept unchecked; none is on a top-5 route.
- **Cost, and who pays:** at most 4 rows per route (R-27, 2.7%). Dropped rows are counted, never guessed.
- **What would change it:** ops identifying the device signal 5 min before departure, which might let those 18
  arrivals be recovered.

### 6. The ops log is not used

It covers the **previous** week (HANDOFF: "last week's ops log") and has no key to join on. It explains nothing in
3–9 Aug, so it cannot excuse any trip. The server never reads it.

## Known limits

- Peak and off-peak trips count the same; riders feel 08:00 more than 21:00.
- Every trip counts the same; there is no rider-count data.
- Lateness runs from the **scheduled** departure, so a late depot departure counts as late. That matches riders' wait.
- `schedule_v2` runtimes are one flat number per route; per-trip planned runtimes vary 35–55 min.
- REC-114 is applied per route. If only some buses on a route are 4xx, this data cannot tell them apart
  (`vehicle_series` keeps only the last two digits).
- If a route appears more than once in `schedule_v2.csv`, the last row is used; earlier rows are ignored silently.

## Re-running it

`route_verdicts()` with defaults reproduces this page. Click in with `route_details("R-14")` (by day and by trip)
and `dropped_rows()` (every dropped id and reason). Settings: `late_threshold_min`, `late_route_cutoff`,
`rec114_routes`, `exclude_route_days`, `trips_path`. The server is `server/cityflo_server.py`;
`.mcp.json` registers it with Claude Code.
