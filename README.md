# Indian Bank Holidays API

Bank holiday lists for India as static JSON, built from RBI's published dates and
[vacanza/holidays](https://github.com/vacanza/holidays), and served by GitHub Pages.

- All India: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/IN.json`
- One state: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/IN-GJ.json`
- Build date and valid state codes: `https://kamlesh-flutter-india.github.io/indian-bank-holidays-api/meta.json`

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

Add the new year's dates to `rbi_holidays.json` once RBI publishes them, usually in December.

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
