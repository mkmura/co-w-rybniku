"""Teatr Ziemi Rybnickiej – https://www.teatrziemirybnickiej.pl/wydarzenia

Cała lista nadchodzących wydarzeń jest na jednej stronie. Każde wydarzenie to link
/wydarzenia/<slug>.html z tekstem w kolejności: rodzaj (Koncert, Film…), daty
("19.12.2026, godz. 13:00", po jednej na termin), tytuł, opcjonalnie podtytuł lub miejsce.
Parser nie zależy od nazw klas CSS, tylko od kolejności tekstu w karcie.
"""
from __future__ import annotations

import re
from datetime import datetime

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

BASE = "https://www.teatrziemirybnickiej.pl"
CARD_HREF = re.compile(r"^/wydarzenia/[^/?#]+\.html$")
DATE = re.compile(r"(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s*,?\s*godz\.?\s*(\d{1,2})[:.](\d{2}))?")
VENUE_HINT = re.compile(r"harcówka|halo!|galeria|zakątek|\bul\.|kutza|rzeczna", re.I)

TYPE_TO_CATEGORIES = {
    "koncert": ["Koncerty"],
    "jam session": ["Koncerty"],
    "spektakl": ["Teatr i kabaret"],
    "operetka": ["Teatr i kabaret"],
    "musical": ["Teatr i kabaret"],
    "opera": ["Teatr i kabaret"],
    "balet": ["Teatr i kabaret"],
    "kabaret": ["Teatr i kabaret"],
    "stand-up": ["Teatr i kabaret"],
    "widowisko": ["Teatr i kabaret"],
    "film": ["Kino"],
    "wystawa": ["Wystawy"],
    "warsztaty": ["Warsztaty"],
    "dla dzieci": ["Dla dzieci"],
    "wydarzenie plenerowe": ["Jarmarki i festyny"],
    "inne": [],
    "festiwal": [],
    "taniec": [],
}


def _is_date_line(line: str) -> bool:
    if not DATE.search(line):
        return False
    rest = DATE.sub("", line)
    rest = re.sub(r"godz\.?|[\s,\-–]", "", rest)
    return len(rest) == 0


def _to_dt(m: re.Match[str], end_of_day: bool = False) -> tuple[datetime, bool]:
    d, mo, y = int(m[1]), int(m[2]), int(m[3])
    if m[4]:
        return datetime(y, mo, d, int(m[4]), int(m[5]), tzinfo=TZ), True
    if end_of_day:
        return datetime(y, mo, d, 23, 59, tzinfo=TZ), False
    return datetime(y, mo, d, 0, 0, tzinfo=TZ), False


def parse_listing(html: str) -> list[Event]:
    soup = BeautifulSoup(html, "html.parser")
    events: list[Event] = []
    seen: set[tuple[str, str]] = set()

    for a in soup.find_all("a", href=CARD_HREF):
        lines = [clean(t) for t in a.get_text("\n").split("\n")]
        lines = [t for t in lines if t]
        date_idx = [i for i, t in enumerate(lines) if _is_date_line(t)]
        if not date_idx:
            continue

        first, last = date_idx[0], date_idx[-1]
        before = lines[:first]
        after = lines[last + 1:]
        kind = next((t for t in before if t.lower() in TYPE_TO_CATEGORIES), "")
        notes = [t for t in before if t != kind]  # np. "Nowy termin"

        img = a.find("img")
        title = after[0] if after else clean(img.get("alt")) if img and img.get("alt") else ""
        if not title:
            continue
        extras = after[1:]
        venue_line = next((t for t in extras if VENUE_HINT.search(t)), None)
        subtitle = [t for t in extras if t != venue_line]

        if venue_line:
            venue, _, address = (p.strip() for p in venue_line.partition(","))
            address = address or None
        else:
            venue, address = "Teatr Ziemi Rybnickiej", "Plac Teatralny im. Kazimierza Kutza 1"

        description = ". ".join(notes + subtitle)
        categories = list(TYPE_TO_CATEGORIES.get(kind.lower(), []))
        for c in classify(title, " ".join(subtitle)):
            if c != "Inne" and c not in categories:
                categories.append(c)
        categories = categories or ["Inne"]
        url = BASE + a["href"]
        image = None
        if img and img.get("src"):
            src = img["src"]
            image = src if src.startswith("http") else BASE + src

        for i in date_idx:
            matches = list(DATE.finditer(lines[i]))
            start, has_time = _to_dt(matches[0])
            end = None
            if len(matches) > 1:
                end, _ = _to_dt(matches[1], end_of_day=True)
                if end <= start:
                    end = None
            key = (url, start.isoformat())
            if key in seen:
                continue
            seen.add(key)
            events.append(
                Event(
                    title=title,
                    start=start,
                    end=end,
                    has_time=has_time,
                    source="teatr_ziemi",
                    url=url,
                    venue=venue,
                    address=address,
                    district=detect_district(venue, address, title) or ("Śródmieście" if not venue_line else None),
                    categories=categories,
                    free=detect_free(f"{title} {description}"),
                    image=image,
                    description=description,
                )
            )
    return events


class TeatrZiemi(Source):
    key = "teatr_ziemi"
    label = "Teatr Ziemi Rybnickiej"
    url = BASE + "/wydarzenia"
    priority = 55

    def fetch(self, now: datetime) -> list[Event]:
        events = parse_listing(http.get_text(self.url))
        return [e for e in events if (e.end or e.start) >= now.replace(hour=0, minute=0)]
