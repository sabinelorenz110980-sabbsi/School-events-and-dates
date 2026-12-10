#!/usr/bin/env python3
"""List upcoming school events and reminders, and export them to .ics.

Usage:
    python scripts/upcoming.py                 # next 14 days
    python scripts/upcoming.py --days 30       # next 30 days
    python scripts/upcoming.py --ics school.ics  # also write a calendar file
    python scripts/upcoming.py --today 2027-01-10  # pretend today is this date
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import sys
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EVENTS = REPO_ROOT / "events.yaml"
VALID_TYPES = {"event", "trip"}


def _to_date(value, field, title):
    if value is None:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        raise ValueError(f"{title!r}: {field} must be YYYY-MM-DD, got {value!r}")


def load_events(path: Path) -> list[dict]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    events = []
    for raw in data.get("events") or []:
        title = raw.get("title")
        if not title:
            raise ValueError(f"Entry without a title: {raw!r}")
        kind = raw.get("type", "event")
        if kind not in VALID_TYPES:
            raise ValueError(f"{title!r}: type must be 'event' or 'trip', got {kind!r}")
        ev = dict(raw)
        ev["type"] = kind
        for field in ("date", "end_date", "consent_deadline", "reminder_date"):
            ev[field] = _to_date(raw.get(field), field, title)
        if ev["date"] is None:
            raise ValueError(f"{title!r}: date is required")
        ev["kit"] = list(raw.get("kit") or [])
        events.append(ev)
    events.sort(key=lambda e: e["date"])
    return events


def upcoming(events, today, days):
    """Events that are on, or start, within [today, today + days]."""
    end = today + dt.timedelta(days=days)
    out = []
    for ev in events:
        last = ev["end_date"] or ev["date"]
        if ev["date"] <= end and last >= today:
            out.append(ev)
    return out


def reminders_due(events, today, days):
    """(date, label, event) for reminders and consent deadlines in the window.

    Overdue reminders are included when the event itself has not happened yet.
    """
    end = today + dt.timedelta(days=days)
    out = []
    for ev in events:
        if (ev["end_date"] or ev["date"]) < today:
            continue
        for field, label in (("reminder_date", "Reminder"), ("consent_deadline", "Consent / payment due")):
            when = ev[field]
            if when and when <= end:
                out.append((when, label, ev))
    out.sort(key=lambda r: r[0])
    return out


def _describe(ev):
    parts = []
    if ev.get("cost"):
        parts.append(f"cost £{float(ev['cost']):.2f}")
    if ev["kit"]:
        parts.append("kit: " + ", ".join(ev["kit"]))
    if ev["consent_deadline"]:
        parts.append(f"consent by {ev['consent_deadline']:%a %d %b}")
    return "; ".join(parts)


def print_report(events, today, days, stream=sys.stdout):
    def w(line=""):
        print(line, file=stream)

    w(f"Today: {today:%a %d %b %Y}  (looking {days} days ahead)")
    w()
    w("Reminders due")
    due = reminders_due(events, today, days)
    if not due:
        w("  none")
    for when, label, ev in due:
        flag = "  OVERDUE" if when < today else ""
        w(f"  {when:%a %d %b}  {label}: {ev['title']}{flag}")
    w()
    w("Upcoming events and trips")
    up = upcoming(events, today, days)
    if not up:
        w("  none")
    for ev in up:
        span = f"{ev['date']:%a %d %b}"
        if ev["end_date"] and ev["end_date"] != ev["date"]:
            span += f" to {ev['end_date']:%a %d %b}"
        w(f"  {span}  [{ev['type']}] {ev['title']}")
        detail = _describe(ev)
        if detail:
            w(f"      {detail}")


def _ics_escape(text):
    return (
        str(text).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    )


def _fold(line):
    """Fold lines longer than 75 octets as RFC 5545 requires."""
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 75:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def _uid(*parts):
    digest = hashlib.sha1("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()[:16]
    return f"{digest}@school-events-and-dates"


def to_ics(events, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//school-events-and-dates//EN",
        "CALSCALE:GREGORIAN",
        "X-WR-CALNAME:School events and trips",
    ]

    def add_event(uid, start, end_excl, summary, description, alarm_days=None, time=None):
        lines.append("BEGIN:VEVENT")
        lines.append(f"UID:{uid}")
        lines.append(f"DTSTAMP:{stamp}")
        if time:
            hh, mm = str(time).split(":")[:2]
            lines.append(f"DTSTART:{start:%Y%m%d}T{int(hh):02d}{int(mm):02d}00")
        else:
            lines.append(f"DTSTART;VALUE=DATE:{start:%Y%m%d}")
            lines.append(f"DTEND;VALUE=DATE:{end_excl:%Y%m%d}")
        lines.append(f"SUMMARY:{_ics_escape(summary)}")
        if description:
            lines.append(f"DESCRIPTION:{_ics_escape(description)}")
        if alarm_days is not None:
            lines.extend([
                "BEGIN:VALARM",
                "ACTION:DISPLAY",
                f"DESCRIPTION:{_ics_escape(summary)}",
                f"TRIGGER:-P{alarm_days}D",
                "END:VALARM",
            ])
        lines.append("END:VEVENT")

    for ev in events:
        desc_parts = [_describe(ev)]
        if ev.get("notes"):
            desc_parts.append(str(ev["notes"]).strip())
        desc = "\n".join(p for p in desc_parts if p)
        last = ev["end_date"] or ev["date"]
        alarm = None
        if ev["reminder_date"] and ev["reminder_date"] < ev["date"]:
            alarm = (ev["date"] - ev["reminder_date"]).days
        multi_day = ev["end_date"] and ev["end_date"] != ev["date"]
        add_event(
            _uid(ev["title"], ev["date"]),
            ev["date"],
            last + dt.timedelta(days=1),
            f"{'Trip' if ev['type'] == 'trip' else 'School'}: {ev['title']}",
            desc,
            alarm_days=alarm,
            time=None if multi_day else ev.get("time"),
        )
        if ev["consent_deadline"]:
            d = ev["consent_deadline"]
            add_event(
                _uid(ev["title"], ev["date"], "consent"),
                d,
                d + dt.timedelta(days=1),
                f"Consent / payment due: {ev['title']}",
                desc,
                alarm_days=2,
            )

    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--file", type=Path, default=DEFAULT_EVENTS, help="events file (default: events.yaml)")
    p.add_argument("--days", type=int, default=14, help="how many days ahead to look (default: 14)")
    p.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today(), help="override today's date")
    p.add_argument("--ics", type=Path, help="write all events to this .ics calendar file")
    args = p.parse_args(argv)

    events = load_events(args.file)
    print_report(events, args.today, args.days)
    if args.ics:
        args.ics.write_text(to_ics(events), encoding="utf-8", newline="")
        print(f"\nWrote {len(events)} events to {args.ics}")


if __name__ == "__main__":
    main()
