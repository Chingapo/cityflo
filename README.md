# Cityflo route lateness — MCP server

A small MCP server that answers Priya's question: which routes were late this week, by how much, and which three
were worst. All numbers are computed in plain Python from `trips.csv`. The verdict and the reasoning behind it are in
[DECISION.md](DECISION.md).

## Install and run

Needs Python 3.10+.

```powershell
pip install -r requirements.txt
```

**With Claude Code:** open this folder. `.mcp.json` registers the server as `cityflo-lateness`; approve it when asked,
then the three tools are available to the agent.

**Any other MCP client:** run it over stdio from the repo root:

```powershell
python server/cityflo_server.py
```

Data is read from `bundle/data/trips.csv` and `bundle/data/schedule_v2.csv`. `ops_log.txt` is never read.

## Tools

| Tool | Returns |
|---|---|
| `route_verdicts` | Every route, worst first: verdict, share of trips late, median lateness, median minutes late among late trips, trip / dropped / excluded counts, a flag if >10% of a route's rows were dropped. Also the fleet's share late and a bad-week flag (above 25%). |
| `route_details(route)` | One route, e.g. `"R-14"`: lateness by day, every kept trip with its lateness and runtime source, and that route's dropped and corrected rows. |
| `dropped_rows` | Every dropped row with trip id, route and reason, plus the rows corrected and kept. |

## Settings

Passed per call; defaults reproduce DECISION.md.

| Setting | Default | Meaning |
|---|---|---|
| `late_threshold_min` | `5` | A trip is late if it is more than this many minutes over its planned runtime. |
| `late_route_cutoff` | `0.30` | A route is LATE if at least this share of its trips are late. |
| `rec114_routes` | `[]` | Routes confirmed to run 4xx buses; they use the `schedule_v2.csv` runtime from its effective date. |
| `exclude_route_days` | `[]` | Route-days to leave out, e.g. `["R-35:2026-08-05"]`. Counted as excluded, not dropped. |
| `trips_path` | bundled file | A different trips `.csv`, e.g. a fresh week. |

## Cleaning rules

Applied in this order, every time:

1. Arrival is not a valid time (e.g. `08:60`) → drop.
2. `tz_offset` is not `+05:30` → convert the arrival to `+05:30`, keep, list as corrected.
3. Same route + scheduled departure + arrival as an earlier row → drop as a repeat (keep the first).
4. Arrival before scheduled departure → drop.

Rows with an invalid route or trip id are dropped and shown only as `(bad id)`, so free text in the file never reaches
the agent.

## Known limits

- If a route appears more than once in `schedule_v2.csv`, the last row is used; earlier rows are ignored silently.
