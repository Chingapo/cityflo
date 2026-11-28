"""Cityflo route lateness MCP server.

Reads trips.csv (and schedule_v2.csv for routes listed in rec114_routes), applies the agreed
cleaning rules, and answers "which routes were late, by how much, worst first".
It never reads ops_log.txt, and it only outputs ids, dates and numbers.
"""
import csv
import re
import statistics
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_TRIPS = ROOT / "bundle" / "data" / "trips.csv"
DEFAULT_SCHEDULE = ROOT / "bundle" / "data" / "schedule_v2.csv"
TIME_FMT = "%Y-%m-%d %H:%M"
LOCAL_OFFSET = timedelta(hours=5, minutes=30)  # IST, what most devices report
DROP_FLAG_SHARE = 0.10  # flag a route that loses more than 10% of its rows
FLEET_BAD_WEEK_SHARE = 0.25  # revisit threshold/cutoff pair if fleet share late goes above this
ROUTE_RE = re.compile(r"^R-\d{1,3}$")
TRIP_RE = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
ROUTE_DAY_RE =re.compile(r"^(R-\d{1,3}):(\d{4}-\d{2}-\d{2})$")


# ---------- loading and cleaning (plain code, no model) ----------

def _parse_time(text):
    try:
        return datetime.strptime(text.strip(), TIME_FMT)
    except (ValueError, AttributeError):
        return None


def _parse_offset(text):
    m = re.fullmatch(r"([+-])(\d{2}):(\d{2})", (text or "").strip())
    if not m:
        return None
    delta = timedelta(hours=int(m.group(2)), minutes=int(m.group(3)))
    return delta if m.group(1) == "+" else -delta


def _load_schedule(path):
    """route -> (effective datetime, revised runtime min)."""
    out = {}
    with open(path, encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            eff = _parse_time(row["effective_date"].strip() + " 00:00")
            out[row["route"].strip()] = (eff, float(row["revised_runtime_min"]))
    return out


def load_trips(trips_path=None, rec114_routes=None, schedule_path=None):
    """Apply the cleaning rules. Returns (kept, dropped, corrected, route_totals).

    Rules, in order:
      1. arrival is not a valid time (e.g. '08:60')      -> drop
      2. tz_offset is not +05:30                          -> convert arrival to +05:30, keep
      3. same route + scheduled departure + arrival as an
         earlier row                                      -> drop as repeat (keep first)
      4. arrival before scheduled departure               -> drop
    """
    path = Path(trips_path) if trips_path else DEFAULT_TRIPS
    if path.suffix.lower() != ".csv":
        raise ValueError("trips_path must be a .csv file")
    if not path.is_file():
        raise FileNotFoundError(f"trips file not found: {path.name}")
    schedule = {}
    if rec114_routes:
        wanted = {str(r).strip() for r in rec114_routes}
        bad = sorted(r for r in wanted if not ROUTE_RE.match(r))
        if bad:
            raise ValueError("rec114_routes entries must look like 'R-14'")
        full = _load_schedule(Path(schedule_path) if schedule_path else DEFAULT_SCHEDULE)
        missing = sorted(wanted - set(full))
        if missing:
            raise ValueError(f"no revised runtime in schedule_v2 for: {', '.join(missing)}")
        schedule = {r: full[r] for r in wanted}

    kept, dropped, corrected = [], [], []
    totals = defaultdict(int)
    seen = set()
    with open(path, encoding="utf-8", newline="") as fh:
        for raw in csv.DictReader(fh):
            row = {k: (v or "") for k, v in raw.items() if k}  # short rows -> empty strings
            trip_id, route = row.get("trip_id", "").strip(), row.get("route", "").strip()
            if not ROUTE_RE.match(route) or not TRIP_RE.match(trip_id):
                # never echo free text from the file; count it under a placeholder
                totals["(bad id)"] += 1
                dropped.append({"trip_id": "(bad id)", "route": "(bad id)", "reason": "bad route or trip id"})
                continue
            totals[route] += 1
            dep = _parse_time(row["scheduled_departure"])
            arr = _parse_time(row["actual_arrival"])
            if dep is None or arr is None:
                dropped.append({"trip_id": trip_id, "route": route, "reason": "unparseable time"})
                continue
            offset = _parse_offset(row["tz_offset"])
            if offset is None:
                dropped.append({"trip_id": trip_id, "route": route, "reason": "unparseable tz_offset"})
                continue
            if offset != LOCAL_OFFSET:
                arr = arr + (LOCAL_OFFSET - offset)
                corrected.append({"trip_id": trip_id, "route": route,
                                  "reason": f"tz_offset {row['tz_offset'].strip()} converted to +05:30"})
            key = (route, row["scheduled_departure"].strip(), row["actual_arrival"].strip())
            if key in seen:
                dropped.append({"trip_id": trip_id, "route": route, "reason": "repeat of earlier row"})
                continue
            seen.add(key)
            if arr < dep:
                dropped.append({"trip_id": trip_id, "route": route, "reason": "arrival before departure"})
                continue
            try:
                runtime = float(row["scheduled_runtime_min"])
            except (ValueError, TypeError):
                dropped.append({"trip_id": trip_id, "route": route, "reason": "unparseable runtime"})
                continue
            runtime_source = "export"
            if route in schedule and dep >= schedule[route][0]:
                runtime, runtime_source = schedule[route][1], "schedule_v2 (REC-114)"
            actual = (arr - dep).total_seconds() / 60
            kept.append({
                "trip_id": trip_id, "route": route, "date": dep.strftime("%Y-%m-%d"),
                "scheduled_departure": dep.strftime(TIME_FMT),
                "runtime_used_min": runtime, "runtime_source": runtime_source,
                "actual_runtime_min": actual, "lateness_min": actual - runtime,
            })
    return kept, dropped, corrected, dict(totals)


def _parse_excludes(exclude_route_days):
    out = set()
    for item in exclude_route_days or []:
        m = ROUTE_DAY_RE.match(str(item).strip())
        if not m:
            raise ValueError("exclude_route_days entries must look like 'R-35:2026-08-05'")
        out.add((m.group(1), m.group(2)))
    return out


def _summarise(trips, threshold):
    lat = [t["lateness_min"] for t in trips]
    late = [x for x in lat if x > threshold]
    return {
        "trips": len(lat),
        "late_trips": len(late),
        "share_late": round(len(late) / len(lat), 3) if lat else None,
        "median_lateness_min": round(statistics.median(lat), 1) if lat else None,
        "median_min_late_when_late": round(statistics.median(late), 1) if late else None,
    }


# ---------- the three answers ----------

def route_verdicts_data(late_threshold_min=5.0, late_route_cutoff=0.30, rec114_routes=None,
                        exclude_route_days=None, trips_path=None):
    excludes = _parse_excludes(exclude_route_days)
    kept, dropped, _, totals = load_trips(trips_path, rec114_routes)
    by_route, excluded = defaultdict(list), defaultdict(int)
    for t in kept:
        if (t["route"], t["date"]) in excludes:
            excluded[t["route"]] += 1
        else:
            by_route[t["route"]].append(t)
    drops = defaultdict(int)
    for d in dropped:
        drops[d["route"]] += 1
    rows = []
    for route in sorted(totals):
        s = _summarise(by_route.get(route, []), late_threshold_min)
        share = s["share_late"]
        rows.append({
            "route": route,
            "verdict": "no data" if share is None else ("LATE" if share >= late_route_cutoff else "on time"),
            **s,
            "rows_in_file": totals[route],
            "dropped_rows": drops[route],
            "excluded_by_setting": excluded[route],
            "high_drop_flag": drops[route] / totals[route] > DROP_FLAG_SHARE,
        })
    rows.sort(key=lambda r: (-(r["share_late"] or 0), -(r["median_lateness_min"] or 0), r["route"]))
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    all_trips = sum(r["trips"] for r in rows)
    fleet_share = round(sum(r["late_trips"] for r in rows) / all_trips, 3) if all_trips else None
    return {
        "fleet_share_late": fleet_share,
        # the 5 min / 30% pair was set on a week where ~19% of fleet trips were late;
        # above 25% the whole fleet had a bad week and the pair should be revisited
        "fleet_bad_week_flag": fleet_share is not None and fleet_share > FLEET_BAD_WEEK_SHARE,
        "settings": {"late_threshold_min": late_threshold_min, "late_route_cutoff": late_route_cutoff,
                     "rec114_routes": sorted(rec114_routes or []), "exclude_route_days": sorted(f"{a}:{b}" for a, b in excludes)},
        "rule": f"trip late if lateness > {late_threshold_min} min; route LATE if share_late >= {late_route_cutoff}; "
                "sorted by share_late, then median, then route id",
        "routes": rows,
    }


def route_details_data(route, late_threshold_min=5.0, rec114_routes=None, exclude_route_days=None, trips_path=None):
    route = str(route).strip()
    if not ROUTE_RE.match(route):
        raise ValueError("route must look like 'R-14'")
    excludes = _parse_excludes(exclude_route_days)
    kept, dropped, corrected, totals = load_trips(trips_path, rec114_routes)
    if route not in totals:
        raise ValueError(f"unknown route {route}")
    trips = [t for t in kept if t["route"] == route]
    by_day = defaultdict(list)
    for t in trips:
        by_day[t["date"]].append(t)
    days = []
    for day in sorted(by_day):
        days.append({"date": day, "excluded_by_setting": (route, day) in excludes,
                     **_summarise(by_day[day], late_threshold_min)})
    return {
        "route": route,
        "settings": {"late_threshold_min": late_threshold_min, "rec114_routes": sorted(rec114_routes or []),
                     "exclude_route_days": sorted(f"{a}:{b}" for a, b in excludes)},
        "by_day": days,
        "trips": [{**{k: t[k] for k in ("trip_id", "scheduled_departure", "runtime_used_min", "runtime_source")},
                   "lateness_min": round(t["lateness_min"], 1),
                   "late": t["lateness_min"] > late_threshold_min,
                   "excluded_by_setting": (route, t["date"]) in excludes}
                  for t in sorted(trips, key=lambda t: t["scheduled_departure"])],
        "dropped_rows": [d for d in dropped if d["route"] == route],
        "corrected_rows": [c for c in corrected if c["route"] == route],
    }


def dropped_rows_data(trips_path=None):
    _, dropped, corrected, totals = load_trips(trips_path)
    reasons = defaultdict(int)
    for d in dropped:
        reasons[d["reason"]] += 1
    return {"rows_in_file": sum(totals.values()), "dropped_count": len(dropped),
            "by_reason": dict(reasons), "dropped": dropped, "corrected_kept": corrected}


# ---------- MCP wrappers ----------

server = MCPServer("cityflo-lateness", instructions=(
    "Route lateness for Cityflo's weekly review. All numbers are computed in code from trips.csv. "
    "Outputs contain only ids, dates and numbers."))


def _safe(fn, *args):
    """Turn bad-input errors into a clean tool error message for the agent."""
    try:
        return fn(*args)
    except (ValueError, FileNotFoundError, KeyError) as exc:
        raise ToolError(str(exc)) from exc


@server.tool()
def route_verdicts(late_threshold_min: float = 5.0, late_route_cutoff: float = 0.30, rec114_routes: list[str] | None = None,
                   exclude_route_days: list[str] | None = None, trips_path: str | None = None) -> dict:
    """Every route, worst first: share of trips over the late threshold, verdict (LATE if share >= cutoff),
    median lateness, median minutes late among late trips, trip counts, dropped rows, high-drop flag (>10%).
    rec114_routes: routes ops confirmed run 4xx buses, e.g. ["R-14"]; those use the schedule_v2.csv
    revised runtime from its effective date. Default empty = export runtimes for every route.
    exclude_route_days: e.g. ["R-35:2026-08-05"] leaves those route-days out."""
    return _safe(route_verdicts_data, late_threshold_min, late_route_cutoff, rec114_routes, exclude_route_days, trips_path)


@server.tool()
def route_details(route: str, late_threshold_min: float = 5.0, rec114_routes: list[str] | None = None,
                  exclude_route_days: list[str] | None = None, trips_path: str | None = None) -> dict:
    """One route: lateness by day, every kept trip with its lateness, and its dropped/corrected rows."""
    return _safe(route_details_data, route, late_threshold_min, rec114_routes, exclude_route_days, trips_path)


@server.tool()
def dropped_rows(trips_path: str | None = None) -> dict:
    """Every dropped row with trip id, route and reason, plus rows corrected and kept."""
    return _safe(dropped_rows_data, trips_path)


if __name__ == "__main__":
    server.run()
