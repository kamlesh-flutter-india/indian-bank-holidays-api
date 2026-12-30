# Indian Bank Holidays API

Bank holiday lists for India as static JSON, built from RBI's published dates and
[vacanza/holidays](https://github.com/vacanza/holidays), and served by GitHub Pages.

- **Everything in one file:** `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/holidays.json`
- All India: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/IN.json`
- One state: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/IN-GJ.json`
- Build date and valid state codes: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/meta.json`

## holidays.json

```json
{
  "date": "2027-05-17",
  "name": "Eid al-Adha (Bakrid)",
  "states": ["AP", "AS", "GJ"],
  "source": "rbi",
  "mayShift": true
}
```

- `states`: codes from `allStates`, which also gives each state's name.
- `source`: `rbi`, `government` (no RBI list for that state and year) or `override`.
- `area`: `national` when the holiday applies to the whole country; absent otherwise.
- `mayShift`: present on future holidays that depend on the moon.
- `kind`: `bank_closing` on the yearly closing of accounts; absent otherwise.
- `notPublished` (per year): states whose RBI list is not out yet. `noRbiOffice`: states RBI does not list.
- A date can have more than one entry. Filter by state code, not by date alone.

## Single-state files

Each file maps dates to names for the current and next year: `{"2027-01-26": "Republic Day"}`

## Where the dates come from

- **RBI**: `rbi_holidays.json`, copied from
  [RBI's holiday page](https://www.rbi.org.in/Scripts/HolidayMatrixDisplay.aspx). Used for every
  state with an RBI office, for the years RBI has published.
- **Government holidays**: the `holidays` library, used where there is no RBI list.

`sources` in `meta.json` shows which one each state and year uses. `IN.json` lists only the days on
which every published RBI office is closed.

RBI lists holidays by office city, so some entries (local elections, for example) may not apply
to the whole state. Sundays and 2nd/4th Saturdays are not included.

## Yearly update

Add the new year's `offices` and `names` (and any `moon_dependent` dates) to `rbi_holidays.json` once RBI publishes them, usually in December.

## Corrections

Edit `overrides.json`. A name adds or renames a holiday; `null` removes it. Use a state
code, or `ALL` for every file.

```json
{
  "ALL": {},
  "GJ": {
    "2027-12-24": "Example extra holiday",
    "2027-12-25": null
  }
}
```

## Bank SMS rules

This repository also publishes rules for reading bank SMS. See [sms/README.md](sms/README.md).
