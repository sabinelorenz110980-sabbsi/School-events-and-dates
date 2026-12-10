# School events and dates

One place to keep track of school events, trips, deadlines and reminders.

## Layout

```
events.yaml                 All events and trips, one entry each (the source of truth)
scripts/upcoming.py         Prints what's coming up and exports a calendar (.ics)
templates/trip/             Copy this folder for each new trip
years/<school-year>/
  term-1-autumn/
    events/                 Letters, timetables, notes for one-off events
    trips/<date>-<name>/    One folder per trip (copied from templates/trip)
  term-2-spring/
  term-3-summer/
tests/                      Checks for the script
```

All entries in `events.yaml` and the two example trip folders are placeholders.
Replace them with real dates from school letters and emails.

## Adding something new

1. Add an entry to `events.yaml`. The fields are listed at the top of that file:
   date, title, type (`event` or `trip`), cost, kit, consent deadline and
   reminder date are the important ones.
2. For a trip, copy `templates/trip/` to
   `years/<school-year>/<term>/trips/<YYYY-MM-DD>-<short-name>/`, fill in the
   README checklist, save the school letter there, and put the folder path in the
   entry's `folder` field.

## Seeing what's coming up

Needs Python 3.9+ and PyYAML (`pip install -r requirements.txt`).

```bash
python scripts/upcoming.py              # events and reminders in the next 14 days
python scripts/upcoming.py --days 30    # look further ahead
python scripts/upcoming.py --ics school.ics   # also export everything as a calendar file
```

Reminders include each entry's `reminder_date` and `consent_deadline`. Reminders
that have passed are marked OVERDUE until the event itself is over.

The `.ics` file can be imported into Google Calendar, Apple Calendar or Outlook.
Each event gets an alert on its reminder date, and each consent deadline is added
as its own all-day entry with an alert two days before.

## Running the checks

```bash
python -m unittest discover -s tests
```
