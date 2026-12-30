"""Builds the API files in docs/ for this year and next year.

holidays.json: every state in one file. IN.json and IN-<STATE>.json: one state each.
"""

import json
import re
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

STATE_NAMES = {
    "AN": "Andaman and Nicobar Islands", "AP": "Andhra Pradesh",
    "AR": "Arunachal Pradesh", "AS": "Assam", "BR": "Bihar", "CG": "Chhattisgarh",
    "CH": "Chandigarh", "DH": "Dadra and Nagar Haveli and Daman and Diu",
    "DL": "Delhi", "GA": "Goa", "GJ": "Gujarat", "HP": "Himachal Pradesh",
    "HR": "Haryana", "JH": "Jharkhand", "JK": "Jammu and Kashmir", "KA": "Karnataka",
    "KL": "Kerala", "LA": "Ladakh", "LD": "Lakshadweep", "MH": "Maharashtra",
    "ML": "Meghalaya", "MN": "Manipur", "MP": "Madhya Pradesh", "MZ": "Mizoram",
    "NL": "Nagaland", "OD": "Odisha", "PB": "Punjab", "PY": "Puducherry",
    "RJ": "Rajasthan", "SK": "Sikkim", "TN": "Tamil Nadu", "TR": "Tripura",
    "TS": "Telangana", "UK": "Uttarakhand", "UP": "Uttar Pradesh", "WB": "West Bengal",
}  # fmt: skip

NATIONAL = {
    "01-26": "Republic Day",
    "08-15": "Independence Day",
    "10-02": "Gandhi Jayanti",
    "12-25": "Christmas",
}

# Government-list holidays whose date depends on the moon being sighted.
MOON_DEPENDENT = re.compile(r"\bId-ul|Bakrid|Muharram|Milad|Jamat|Shab", re.IGNORECASE)


def write_json(path, data, compact_lists=False):
    text = json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    if compact_lists:  # Put lists of state codes on one line
        text = re.sub(
            r'\[\s+("[A-Z]{2}"(?:,\s+"[A-Z]{2}")*)\s+\]',
            lambda m: "[" + re.sub(r"\s+", " ", m[1]) + "]",
            text,
        )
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


def combined(year, states, by_state, sources, rbi, overrides, today):
    """One year of holidays.json: one entry per holiday, listing its states."""
    entries = {}
    for state in states:
        from_rbi = sources[state][str(year)] == "rbi"
        changed = {**overrides.get("ALL", {}), **overrides.get(state, {})}
        for day, label in by_state[state].items():
            if not day.startswith(str(year)):
                continue
            if day in changed:
                source, name = "override", label
            elif from_rbi:
                source, name = "rbi", rbi["names"][day]
            elif date.fromisoformat(day).weekday() == 6:
                continue  # Like RBI's list, leave out holidays that fall on a Sunday
            else:
                source, name = "government", label.replace("; ", " / ")
            entries.setdefault((day, name, source), []).append(state)

    # National holidays get one entry for the whole country, even on a Sunday.
    for month_day, national_name in NATIONAL.items():
        day = f"{year}-{month_day}"
        same_day = [key for key in entries if key[0] == day]
        covered = {s for key in same_day for s in entries[key]}
        sunday = date.fromisoformat(day).weekday() == 6
        if any(key[2] == "override" for key in same_day):
            continue
        if covered == set(states) or (sunday and not covered):
            for key in same_day:
                del entries[key]
            source = "government" if sunday else "rbi"
            entries[day, national_name, source] = list(states)

    listed = []
    for (day, name, source), where in entries.items():
        entry = {"date": day, "name": name, "states": where, "source": source}
        if day[5:] in NATIONAL and len(where) == len(states):
            entry["area"] = "national"
        if source == "government":
            moon = bool(MOON_DEPENDENT.search(name))
        else:
            moon = source == "rbi" and day in rbi["moon_dependent"]
        if moon and day >= today:
            entry["mayShift"] = True
        if source == "rbi" and day.endswith("-04-01"):
            entry["kind"] = "bank_closing"
        listed.append(entry)
    order = {"rbi": 0, "override": 1, "government": 2}
    listed.sort(key=lambda e: (e["date"], order[e["source"]], e["name"]))

    return {
        "year": year,
        "notPublished": [
            s for s in states if s in RBI_OFFICES and sources[s][str(year)] != "rbi"
        ],
        "holidays": listed,
    }


def main():
    DOCS.mkdir(exist_ok=True)
    now = datetime.now(timezone.utc)
    years = [now.year, now.year + 1]
    states = sorted(holidays.list_supported_countries(include_aliases=False)["IN"])
    overrides = load_overrides({"ALL", *states})

    rbi = json.loads((ROOT / "rbi_holidays.json").read_text(encoding="utf-8"))
    sources = {}
    by_state = {}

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
                listed = {day: listed.get(day, rbi["names"][day]) for day in dates}
            data.update(listed)

        for scope in ("ALL", state):
            for day, label in overrides.get(scope, {}).items():
                if label is None:
                    data.pop(day, None)  # Remove a holiday
                else:
                    data[day] = label  # Add or rename a holiday

        by_state[state] = data
        filename = f"IN-{state}.json" if state else "IN.json"
        write_json(DOCS / filename, dict(sorted(data.items())))

    today = now.date().isoformat()
    write_json(
        DOCS / "holidays.json",
        {
            "version": 1,
            "source": f"Reserve Bank of India, {rbi['source']}",
            "readOn": rbi["fetched"],
            "allStates": [{"code": s, "name": STATE_NAMES[s]} for s in states],
            "noRbiOffice": [s for s in states if s not in RBI_OFFICES],
            "years": [
                combined(year, states, by_state, sources, rbi, overrides, today)
                for year in years
            ],
        },
        compact_lists=True,
    )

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
