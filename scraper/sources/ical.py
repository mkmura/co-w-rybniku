"""Publiczne kalendarze iCal (.ics), w tym Google Calendar.

To sposób na miejsca, które mają tylko Facebooka: wystarczy publiczny kalendarz z wydarzeniami
(organizator albo Ty sam zakładasz kalendarz „Rybnik na stronę” i dodajesz do niego wydarzenia).
Adresy kalendarzy wpisujesz w data/ical_sources.json, kodu nie trzeba zmieniać.
Wydarzenia powtarzalne (RRULE) są rozwijane na najbliższe pół roku.
"""
from __future__ import annotations

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path

import icalendar
import recurring_ical_events

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

CONFIG = Path(__file__).resolve().parents[2] / "data" / "ical_sources.json"
HORIZON_DAYS = 180


def normalize_url(url: str) -> str:
    """Facebook i Apple podają kalendarze jako webcal://, a pobieramy je zwykłym https."""
    url = url.strip()
    return re.sub(r"^webcals?://", "https://", url, flags=re.I)


def _to_dt(value) -> tuple[datetime, bool]:
    """Zamienia wartość z iCal na czas lokalny; drugi element: czy znamy godzinę."""
    if isinstance(value, datetime):
        return (value.astimezone(TZ) if value.tzinfo else value.replace(tzinfo=TZ)), True
    return datetime(value.year, value.month, value.day, tzinfo=TZ), False


def parse_ics(
    text: str | bytes,
    *,
    key: str,
    now: datetime,
    city: str = "Rybnik",
    page_url: str = "",
    default_venue: str | None = None,
    default_address: str | None = None,
    free: bool | None = None,
    horizon_days: int = HORIZON_DAYS,
    require_location: bool = False,
    exclude_regex: str | None = None,
) -> list[Event]:
    cal = icalendar.Calendar.from_ical(text)
    first_day = now.date()
    last_day = first_day + timedelta(days=horizon_days)
    events: list[Event] = []
    exclude = re.compile(exclude_regex, re.I) if exclude_regex else None

    for comp in recurring_ical_events.of(cal).between(first_day, last_day):
        if comp.name != "VEVENT" or str(comp.get("STATUS", "")).upper() == "CANCELLED":
            continue
        title = clean(str(comp.get("SUMMARY", "")))
        if not title or comp.get("DTSTART") is None:
            continue
        start, has_time = _to_dt(comp["DTSTART"].dt)
        if require_location and not clean(str(comp.get("LOCATION", ""))):
            continue  # np. prywatne zaproszenia z Facebooka zwykle nie mają miejsca
        if exclude and exclude.search(f"{title} {comp.get('DESCRIPTION', '')}"):
            continue

        end = None
        if comp.get("DTEND") is not None:
            end, _ = _to_dt(comp["DTEND"].dt)
            if not has_time:
                end -= timedelta(days=1)  # w iCal koniec całodniowego wydarzenia jest wyłączny
                end = end.replace(hour=23, minute=59)
            if end <= start or (not has_time and end.date() == start.date()):
                end = None

        venue, address = default_venue, default_address
        location = clean(str(comp.get("LOCATION", "")))
        if location:
            parts = [p.strip() for p in location.split(",") if p.strip() and p.strip().lower() != city.lower()]
            venue = parts[0] if parts else venue
            address = ", ".join(parts[1:]) or address

        description = clean(re.sub(r"<[^>]+>", " ", str(comp.get("DESCRIPTION", ""))))[:400]
        url = str(comp.get("URL", "")).strip()
        if not url.startswith(("http://", "https://")):
            m = re.search(r"https?://\S+", description)
            url = m[0].rstrip(").,") if m else page_url

        events.append(
            Event(
                title=title,
                start=start,
                end=end,
                has_time=has_time,
                source=key,
                url=url,
                venue=venue,
                address=address,
                district=detect_district(venue, address, title),
                city=city,
                categories=classify(title, description),
                free=free if free is not None else detect_free(f"{title} {description}"),
                description=description,
            )
        )
    events.sort(key=lambda e: e.start)
    return events


class ICalSource(Source):
    def __init__(self, key: str, label: str, ics_url: str, *, city: str = "Rybnik", page_url: str = "",
                 venue: str | None = None, address: str | None = None, free: bool | None = None,
                 priority: int = 60, private: bool = False, require_location: bool = False,
                 exclude_regex: str | None = None):
        self.key, self.label, self.ics_url = key, label, normalize_url(ics_url)
        self.private, self.require_location, self.exclude_regex = private, require_location, exclude_regex
        self.url = page_url or ("" if private else self.ics_url)
        self.city, self.priority = city, priority
        self.venue, self.address, self.free = venue, address, free

    def fetch(self, now: datetime) -> list[Event]:
        resp = http.get(self.ics_url)
        return parse_ics(resp.content, key=self.key, now=now, city=self.city, page_url=self.url,
                         default_venue=self.venue, default_address=self.address, free=self.free,
                         require_location=self.require_location, exclude_regex=self.exclude_regex)


def sources_from_config(path: Path = CONFIG) -> list[ICalSource]:
    """data/ical_sources.json: lista {key, label, ics | ics_env, page_url, city, venue, address, free,
    priority, require_location, exclude_regex}.

    „ics_env” to nazwa zmiennej środowiskowej (w GitHubie: sekret Actions) z tajnym adresem kalendarza,
    np. osobistym kalendarzem wydarzeń z Facebooka. Gdy zmiennej nie ma, wpis jest pomijany po cichu."""
    if not path.exists():
        return []
    out = []
    for row in json.loads(path.read_text(encoding="utf-8")):
        private = bool(row.get("ics_env"))
        ics = os.environ.get(row["ics_env"], "") if private else str(row.get("ics", ""))
        ics = normalize_url(ics)
        if not (row.get("key") and row.get("label") and ics.startswith("http")):
            continue  # niekompletny wpis pomijamy, żeby nie zepsuć reszty
        out.append(ICalSource(
            "ical_" + re.sub(r"[^a-z0-9_]", "", str(row["key"]).lower()),
            row["label"], ics,
            city=row.get("city", "Rybnik"), page_url=row.get("page_url", ""),
            venue=row.get("venue"), address=row.get("address"), free=row.get("free"),
            priority=int(row.get("priority", 60)), private=private,
            require_location=bool(row.get("require_location", False)),
            exclude_regex=row.get("exclude_regex"),
        ))
    return out
