"""Powiatowa i Miejska Biblioteka Publiczna w Rybniku – https://www.biblioteka.rybnik.pl/wydarzenia/

Wydarzenia to typ wpisu „wydarzenie” w REST API WordPressa, a data, godzina i rodzaj
wstępu siedzą w polu meta_box (pimbp_event_*).
"""
from __future__ import annotations

import re
from datetime import datetime

import requests

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

BASE = "https://www.biblioteka.rybnik.pl"
API = BASE + "/wp-json/wp/v2"
FIELDS = "id,link,title,excerpt,meta_box,kategoria_wydarzenia,date"


def _dt(date: str | None, hour: str | None) -> tuple[datetime | None, bool]:
    if not date:
        return None, False
    m = re.match(r"(\d{1,2})[:.](\d{2})", hour or "")
    h, mi = (int(m[1]), int(m[2])) if m else (0, 0)
    y, mo, d = (int(x) for x in date.split("-"))
    return datetime(y, mo, d, h, mi, tzinfo=TZ), bool(m)


def parse_events(items: list[dict], branches: dict[int, str], categories: dict[int, str], now: datetime) -> list[Event]:
    events = []
    for it in items:
        meta = it.get("meta_box") or {}
        start, has_time = _dt(meta.get("pimbp_event_date"), meta.get("pimbp_event_hour"))
        if start is None:
            continue
        end, _ = _dt(meta.get("pimbp_event_date_end") or meta.get("pimbp_event_date"), meta.get("pimbp_event_hour_end"))
        if (end or start) < now.replace(hour=0, minute=0):
            continue
        title = clean(it.get("title", {}).get("rendered", ""))
        description = clean(re.sub(r"<[^>]+>", " ", it.get("excerpt", {}).get("rendered", "")))[:400]
        branch_ids = [int(b) for b in meta.get("events_to_branches_to", []) if str(b).isdigit()]
        venue = clean(meta.get("pimbp_event_alternative_location_name")) or next(
            (branches[b] for b in branch_ids if b in branches), "Biblioteka"
        )
        address = clean(meta.get("pimbp_event_alternative_location_address")) or None
        admission = (meta.get("pimbp_event_admission_type") or "").lower()
        details = clean(meta.get("pimbp_event_admission_details"))
        free = {"free": True, "paid": False}.get(admission)
        if free is None:
            free = detect_free(details or description)
        cat_names = [categories[c] for c in it.get("kategoria_wydarzenia", []) if c in categories]
        events.append(
            Event(
                title=title,
                start=start,
                end=end if end and end > start else None,
                has_time=has_time,
                source="biblioteka",
                url=it.get("link", ""),
                venue=venue,
                address=address,
                district=detect_district(venue, address),
                categories=classify(title, " ".join(cat_names)) if not cat_names else classify(" ".join(cat_names), title),
                free=free,
                price=details or None if free is False else None,
                description=description,
            )
        )
    return events


class Biblioteka(Source):
    key = "biblioteka"
    label = "Biblioteka Publiczna w Rybniku"
    url = BASE + "/wydarzenia/"
    priority = 60

    def _names(self, endpoint: str, field: str) -> dict[int, str]:
        rows = http.get_json(f"{API}/{endpoint}?per_page=100&_fields=id,{field}")
        out = {}
        for r in rows:
            name = r.get(field)
            name = name.get("rendered") if isinstance(name, dict) else name
            out[int(r["id"])] = clean(name)
        return out

    def fetch(self, now: datetime) -> list[Event]:
        branches = self._names("filie", "title")
        categories = self._names("kategoria_wydarzenia", "name")
        events: list[Event] = []
        for page in range(1, 6):  # najnowsze ~500 wpisów
            try:
                items = http.get_json(f"{API}/wydarzenie?per_page=100&page={page}&_fields={FIELDS}")
            except requests.HTTPError as exc:
                if exc.response is not None and exc.response.status_code == 400:
                    break  # numer strony poza zakresem
                raise
            page_events = parse_events(items, branches, categories, now)
            events += page_events
            if not page_events:  # nic nadchodzącego na tej stronie – starsze też nie będą
                break
        return events
