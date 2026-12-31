"""Miejski Ośrodek Kultury w Radlinie – kalendarz: https://mok.radlin.pl/wydarzenia-harmonogram.html

Widok listy to tabela: Termin | Godzina | Tytuł | Miejsce | Kategorie.
Wiersz bez daty należy do tej samej daty co poprzedni.
"""
from __future__ import annotations

import re
from datetime import datetime

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_free, sentence_case
from .base import Source

BASE = "https://mok.radlin.pl"
DATE = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})")
HOURS = re.compile(r"(\d{1,2}):(\d{2})(?:\s*-\s*(\d{1,2}):(\d{2}))?")
HREF = re.compile(r"location\.href\s*=\s*\('([^']+)'\)")


def parse_harmonogram(html: str) -> list[Event]:
    soup = BeautifulSoup(html, "html.parser")
    events: list[Event] = []
    current_date: tuple[int, int, int] | None = None

    for tr in soup.select("table.widok_listy tbody tr"):
        cells = tr.find_all("td", recursive=False)
        if len(cells) < 4:
            continue
        date_txt, hour_txt, title_txt, place_txt = (clean(c.get_text(" ")) for c in cells[:4])
        cats_txt = clean(cells[4].get_text(" ")) if len(cells) > 4 else ""

        m = DATE.search(date_txt)
        if m:
            current_date = (int(m[3]), int(m[2]), int(m[1]))
        if current_date is None or not title_txt:
            continue

        h = HOURS.search(hour_txt)
        sh, sm = (int(h[1]), int(h[2])) if h else (0, 0)
        y, mo, d = current_date
        start = datetime(y, mo, d, sh, sm, tzinfo=TZ)
        end = datetime(y, mo, d, int(h[3]), int(h[4]), tzinfo=TZ) if h and h[3] else None
        if end and end <= start:
            end = None

        onclick = HREF.search(tr.get("onclick", ""))
        url = BASE + onclick[1] if onclick else BASE + "/wydarzenia-harmonogram.html"
        title = sentence_case(title_txt)
        events.append(
            Event(
                title=title,
                start=start,
                end=end,
                has_time=bool(h),
                source="mok_radlin",
                url=url,
                venue=sentence_case(place_txt) if place_txt else "Miejski Ośrodek Kultury w Radlinie",
                address=None,
                district=None,
                city="Radlin",
                categories=classify(title, cats_txt),
                free=detect_free(title),
            )
        )
    return events


class MokRadlin(Source):
    key = "mok_radlin"
    label = "Miejski Ośrodek Kultury w Radlinie"
    url = BASE + "/wydarzenia-harmonogram.html"
    city = "Radlin"
    priority = 50

    def fetch(self, now: datetime) -> list[Event]:
        events = parse_harmonogram(http.get_text(self.url))
        return [e for e in events if (e.end or e.start) >= now.replace(hour=0, minute=0)]
