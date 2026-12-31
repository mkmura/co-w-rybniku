"""Miejski kalendarz wydarzeń: https://www.rybnik.eu/czas-wolny/kalendarz-wydarzen

Strona ładuje listę z https://www.rybnik.eu/json (tablica {text, start, end}),
a szczegóły (miejsce, opis, link do biletów) są na podstronie każdego wydarzenia.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import http
from ..model import Event, parse_dt
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

BASE = "https://www.rybnik.eu"


@dataclass
class ListItem:
    title: str
    url: str
    start: datetime
    end: datetime | None


def parse_list(payload: list[dict]) -> list[ListItem]:
    items = []
    for row in payload:
        soup = BeautifulSoup(row.get("text", ""), "html.parser")
        a = soup.find("a")
        start = parse_dt(row.get("start"))
        if a is None or start is None:
            continue
        items.append(ListItem(clean(a.get_text()), urljoin(BASE, a.get("href", "")), start, parse_dt(row.get("end"))))
    return items


def parse_detail(html: str) -> dict:
    """Wyciąga miejsce, opis, obrazek i link do biletów ze strony wydarzenia."""
    soup = BeautifulSoup(html, "html.parser")
    out: dict = {"venue": None, "address": None, "description": "", "image": None, "ticket_url": None}

    loc = soup.select_one(".event-location")
    if loc:
        name = loc.select_one('[itemprop="name"]')
        street = loc.select_one('[itemprop="streetAddress"]')
        out["venue"] = clean(name.get_text()) if name else None
        out["address"] = clean(street.get_text()) if street else None

    frame = soup.select_one("div.frame-type-news_newsdetail")
    if frame:
        ticket = frame.find("a", attrs={"title": "KUP BILET"})
        if ticket:
            out["ticket_url"] = ticket.get("href") or None
            ticket.decompose()  # sam przycisk nie jest częścią opisu
        paragraphs = [clean(p.get_text(" ")) for p in frame.find_all("p") if not p.find_parent(class_="event-details")]
        out["description"] = " ".join(p for p in paragraphs if p)

    og = soup.find("meta", property="og:image")
    if og and og.get("content"):
        out["image"] = og["content"]
    return out


def build_event(item: ListItem, detail: dict | None) -> Event:
    d = detail or {}
    description = d.get("description") or ""
    free = detect_free(description)
    if d.get("ticket_url") and free is not True:
        free = False
    venue, address = d.get("venue"), d.get("address")
    return Event(
        title=item.title,
        start=item.start,
        end=item.end if item.end and item.end > item.start else None,
        has_time=not (item.start.hour == 0 and item.start.minute == 0),
        source="rybnik_eu",
        url=item.url,
        venue=venue,
        address=address,
        district=detect_district(venue, address, item.title),
        categories=classify(item.title, description[:300]),
        free=free,
        image=d.get("image"),
        description=description[:400],
        ticket_url=d.get("ticket_url"),
    )


class RybnikEu(Source):
    key = "rybnik_eu"
    label = "Kalendarz wydarzeń Urzędu Miasta Rybnika"
    url = BASE + "/czas-wolny/kalendarz-wydarzen"
    priority = 70

    def fetch(self, now: datetime) -> list[Event]:
        items = parse_list(http.get_json(BASE + "/json"))
        events = []
        for item in items:
            if (item.end or item.start) < now:
                continue
            try:
                detail = parse_detail(http.get_text(item.url))
            except Exception as exc:  # jedno zepsute wydarzenie nie psuje reszty
                print(f"  [rybnik_eu] brak szczegółów dla {item.url}: {exc}")
                detail = None
            events.append(build_event(item, detail))
        return events
