"""Builds docs/IN.json and docs/IN-<STATE>.json for this year and next year."""

import json
from datetime import date, datetime, timezone
from pathlib import Path

import holidays

ROOT = Path(__file__).resolve().parent
DOCS = ROOT / "docs"

# The RBI regional office whose list is used for each state. States without an
# office of their own are left out and use the government holiday list.
RBI_OFFICES = {
    "AP": "Vijayawada", "AR": "Itanagar", "AS": "Guwahati", "BR": "Patna",
    "CG": "Raipur", "CH": "Chandigarh", "DL": "New Delhi", "GA": "Panaji",
    "GJ": "Ahmedabad", "HP": "Shimla", "JH": "Ranchi", "JK": "Jammu",
    "KA": "Bengaluru", "KL": "Kochi", "MH": "Mumbai", "ML": "Shillong",
    "MN": "Imphal", "MP": "Bhopal", "MZ": "Aizawl", "NL": "Kohima",
    "OD": "Bhubaneswar", "RJ": "Jaipur", "SK": "Gangtok", "TN": "Chennai",
    "TR": "Agartala", "TS": "Hyderabad", "UK": "Dehradun", "UP": "Lucknow",
    "WB": "Kolkata",
}  # fmt: skip


def write_json(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")


def load_overrides(valid_scopes):
    path = ROOT / "overrides.json"
    if not path.exists():
        return {}
    overrides = json.loads(path.read_text(encoding="utf-8"))
    # Fail the build on a typo rather than silently ignoring or publishing it.
    for scope, entries in overrides.items():
        if scope not in valid_scopes:
            raise SystemExit(f"overrides.json: unknown state code {scope!r}")
        for day in entries:
            try:
                valid = date.fromisoformat(day).isoformat() == day
            except ValueError:
                valid = False
            if not valid:
                raise SystemExit(f"overrides.json: bad date {day!r} in {scope}")
    return overrides


def rbi_dates(rbi, state, year):
    """RBI's dates for a state and year, or None if RBI has not published them.

    For all-India (state None) these are the days every published office is closed.
    """
    if state:
        return rbi["offices"].get(RBI_OFFICES.get(state), {}).get(str(year))
    lists = [set(o[str(year)]) for o in rbi["offices"].values() if str(year) in o]
    return set.intersection(*lists) if lists else None


def main():
    DOCS.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    years = [now.year, now.year + 1]
    states = sorted(holidays.list_supported_countries(include_aliases=False)["IN"])
    overrides = load_overrides({"ALL", *states})

    rbi = json.loads((ROOT / "rbi_holidays.json").read_text(encoding="utf-8"))
    sources = {}

    for state in [None, *states]:
        data = {}
        source = sources[state or "IN"] = {}
        for year in years:
            calendar = holidays.country_holidays("IN", subdiv=state, years=year)
            listed = {day.isoformat(): name for day, name in calendar.items()}
            dates = rbi_dates(rbi, state, year)
            source[str(year)] = "government" if dates is None else "rbi"
            if dates is not None:
                # RBI decides the dates. Its names cover every state at once, so
                # prefer the state's own name for the day where there is one.
                listed = {day: listed.get(day, rbi["descriptions"][day]) for day in dates}
            data.update(listed)

        for scope in ("ALL", state):
            for day, label in overrides.get(scope, {}).items():
                if label is None:
                    data.pop(day, None)  # Remove a holiday
                else:
                    data[day] = label  # Add or rename a holiday

        filename = f"IN-{state}.json" if state else "IN.json"
        write_json(DOCS / filename, dict(sorted(data.items())))

    # The date changes on every weekly run, so each run makes a commit. Without
    # commits, GitHub disables scheduled workflows in public repos after 60 days.
    write_json(
        DOCS / "meta.json",
        {
            "updated": now.date().isoformat(),
            "years": years,
            "holidays_version": holidays.__version__,
            "states": states,
            "sources": sources,
        },
    )


if __name__ == "__main__":
    main()
