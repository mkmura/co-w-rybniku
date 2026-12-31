"""Strony na WordPressie z wtyczką „The Events Calendar” mają otwarte API:
    {base}/wp-json/tribe/events/v1/events
Jeden adapter obsługuje każdą taką stronę – wystarczy dopisać wpis w registry.
"""
from __future__ import annotations

import html
import re
from datetime import datetime
from urllib.parse import urlencode

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source


def _plain(value: str | None, limit: int = 400) -> str:
    text = re.sub(r"<[^>]+>", " ", value or "")
    return clean(text)[:limit]


def _free_from_cost(ev: dict) -> tuple[bool | None, str | None]:
    cost = clean(html.unescape(ev.get("cost") or ""))
    values = [str(v).replace(",", ".") for v in (ev.get("cost_details") or {}).get("values", [])]
    nums = []
    for v in values:
        try:
            nums.append(float(v))
        except ValueError:
            pass
    if re.search(r"bezp[łl]atn|wolny|darmow", cost, re.I) or (nums and all(n == 0 for n in nums)):
        return True, None
    if nums or re.search(r"\d", cost):
        return False, cost or None
    return None, None


def parse_events(payload: dict, source: str, city: str, default_venue: str | None,
                 default_address: str | None, default_district: str | None) -> list[Event]:
    events = []
    for ev in payload.get("events", []):
        start = datetime.strptime(ev["start_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ)
        end = datetime.strptime(ev["end_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TZ) if ev.get("end_date") else None
        venue_obj = ev.get("venue") if isinstance(ev.get("venue"), dict) else {}
        venue = clean(html.unescape(venue_obj.get("venue", ""))) or default_venue
        address = ", ".join(x for x in (venue_obj.get("address"), venue_obj.get("city")) if x) or default_address
        title = clean(html.unescape(ev.get("title", "")))
        description = _plain(ev.get("description") or ev.get("excerpt"))
        free, price = _free_from_cost(ev)
        if free is None:
            free = detect_free(description)
        image = ev.get("image")
        image = image.get("url") if isinstance(image, dict) else (image or None)
        cats = [clean(html.unescape(c.get("name", ""))) for c in ev.get("categories", [])]
        events.append(
            Event(
                title=title,
                start=start,
                end=end if end and end > start else None,
                has_time=not ev.get("all_day", False),
                source=source,
                url=ev.get("url") or "",
                venue=venue,
                address=address,
                district=detect_district(venue, address) or default_district,
                city=city,
                categories=classify(title, " ".join(cats), description[:200]),
                free=free,
                price=price,
                image=image or None,
                description=description,
                ticket_url=ev.get("website") or None,
            )
        )
    return events


class TribeSource(Source):
    def __init__(self, key: str, label: str, base: str, *, city: str = "Rybnik", priority: int = 60,
                 default_venue: str | None = None, default_address: str | None = None,
                 default_district: str | None = None, page_url: str | None = None):
        self.key, self.label, self.city, self.priority = key, label, city, priority
        self.base = base.rstrip("/")
        self.url = page_url or self.base
        self.default_venue, self.default_address, self.default_district = default_venue, default_address, default_district

    def fetch(self, now: datetime) -> list[Event]:
        query = urlencode({"per_page": 50, "start_date": now.strftime("%Y-%m-%d")})
        url: str | None = f"{self.base}/wp-json/tribe/events/v1/events?{query}"
        events: list[Event] = []
        for _ in range(20):  # twardy limit stron
            if not url:
                break
            payload = http.get_json(url)
            events += parse_events(payload, self.key, self.city, self.default_venue, self.default_address, self.default_district)
            url = payload.get("next_rest_url")
        return events
