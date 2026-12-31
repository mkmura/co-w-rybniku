"""Dom Kultury Chwałowice – strona „Repertuar” (https://www.dkchwalowice.pl/repertuar.html).

Repertuar to zwykły tekst z miesiącami jako nagłówkami i liniami w stylu:
    09.01. godz. 7:00 - Jarmark staroci i rękodzieła. Rybnicki Deptak ... Wstęp wolny.
Parsujemy go regułami; „Impreza zamknięta” pomijamy.
"""
from __future__ import annotations

import re
from datetime import datetime

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free, norm
from .base import Source

BASE = "https://www.dkchwalowice.pl"
VENUE = "Dom Kultury Chwałowice"
ADDRESS = "ul. 1 Maja 91b, Rybnik"

MONTHS = {
    "styczen": 1, "luty": 2, "marzec": 3, "kwiecien": 4, "maj": 5, "czerwiec": 6,
    "lipiec": 7, "sierpien": 8, "wrzesien": 9, "pazdziernik": 10, "listopad": 11, "grudzien": 12,
}
HEADER = re.compile(r"^(?P<m>[A-Za-zĄĆĘŁŃÓŚŹŻąćęłńóśźż]+)\s+(?P<y>\d{4})\s*r?\.?$")
LINE = re.compile(
    r"^(?P<d>\d{1,2})\.(?P<m>\d{1,2})\.?\s*(?:[,–-]?\s*godz\.?\s*(?P<h>\d{1,2})[:.](?P<mi>\d{2}))?\s*[-–—:]\s*(?P<rest>.+)$"
)
# Miejsca inne niż sam dom kultury, rozpoznawane po słowach w opisie.
VENUE_HINTS = [
    ("deptak", "Rybnicki Deptak", None),
    ("sanktuarium", "Sanktuarium św. Teresy od Dzieciątka Jezus", "Chwałowice"),
    ("kosciele", "Kościół w Chwałowicach", "Chwałowice"),
    ("ogrod spoleczn", "Ogród społeczny, Park Górnika", "Chwałowice"),
]


def _title_from(rest: str) -> str:
    quoted = re.match(r'^[„"“](.+?)[”"”]', rest)
    if quoted:
        return quoted.group(1).strip()
    first = re.split(r"(?<=[.!?])\s+", rest, maxsplit=1)[0].rstrip(".")
    first = re.split(r"\s[-–—]\s", first, maxsplit=1)[0]
    if len(first) > 110:
        first = first[:107].rstrip() + "…"
    return first[:1].upper() + first[1:]


def parse_repertuar(html: str, today: datetime) -> list[Event]:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("#c-content") or soup
    year, month_ctx = today.year, None
    events: list[Event] = []

    for p in root.find_all("p"):
        text = clean(p.get_text(" "))
        if not text:
            continue
        head = HEADER.match(text)
        if head and norm(head["m"]) in MONTHS:
            month_ctx, year = MONTHS[norm(head["m"])], int(head["y"])
            continue
        m = LINE.match(text)
        if not m:
            continue
        day, month = int(m["d"]), int(m["m"])
        y = year + 1 if month_ctx and month < month_ctx else year
        hour, minute = (int(m["h"]), int(m["mi"])) if m["h"] else (0, 0)
        try:
            start = datetime(y, month, day, hour, minute, tzinfo=TZ)
        except ValueError:
            continue
        rest = m["rest"].strip()
        if re.search(r"impreza\s+zamkni[eę]ta", rest, re.I):
            continue

        venue, district = VENUE, "Chwałowice"
        rest_norm = norm(rest)
        for needle, name, dist in VENUE_HINTS:
            if needle in rest_norm:
                venue, district = name, dist or detect_district(name)
                break

        link = p.find("a", href=True)
        title = _title_from(rest)
        free = detect_free(rest)
        if link and free is not True:
            free = False
        events.append(
            Event(
                title=title,
                start=start,
                has_time=bool(m["h"]),
                source="dk_chwalowice",
                url=BASE + "/repertuar.html",
                venue=venue,
                address=ADDRESS if venue == VENUE else None,
                district=district,
                categories=classify(title, rest[:200]),
                free=free,
                description=rest[:400],
                ticket_url=link["href"] if link else None,
            )
        )
    return events


class DkChwalowice(Source):
    key = "dk_chwalowice"
    label = "Dom Kultury Chwałowice (repertuar)"
    url = BASE + "/repertuar.html"
    priority = 40

    def fetch(self, now: datetime) -> list[Event]:
        events = parse_repertuar(http.get_text(self.url), now)
        return [e for e in events if (e.end or e.start) >= now.replace(hour=0, minute=0)]
