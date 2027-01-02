"""Powiatowa i Miejska Biblioteka Publiczna w Rybniku – https://www.biblioteka.rybnik.pl/wydarzenia/

Wydarzenia to typ wpisu „wydarzenie” w REST API WordPressa, a data, godzina i rodzaj
wstępu siedzą w polu meta_box (pimbp_event_*).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta

import requests

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

BASE = "https://www.biblioteka.rybnik.pl"
API = BASE + "/wp-json/wp/v2"
FIELDS = "id,link,title,excerpt,content,meta_box,kategoria_wydarzenia,date"

MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "wrzesnia": 9, "października": 10, "pazdziernika": 10,
    "listopada": 11, "grudnia": 12,
}
# Pozycja listy w opisie: „7 stycznia 10.00 Tu Czytamy 0-2” albo „14 stycznia 17.00 – Tu Czytamy 3-6”.
_SCHEDULE_ITEM = re.compile(
    r"^(\d{1,2})\s+(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?[\s,:;–—-]*(?:godz\.?\s*)?(\d{1,2})[.:](\d{2})\s*[–—-]?\s*(.+)$",
    re.IGNORECASE,
)


def _plain(html: str | None) -> str:
    return clean(re.sub(r"<[^>]+>", " ", html or ""))


def parse_schedule(content_html: str, start: datetime) -> list[tuple[datetime, str]]:
    """Harmonogram z listy w opisie wydarzenia (np. „Plan zajęć na styczeń”): lista (termin, nazwa).

    Biblioteka wpisuje cykle takie jak „Tu czytamy” jako jedno wydarzenie z zakresem dat, a prawdziwe terminy
    z godzinami siedzą w punktach listy. Zwraca pustą listę, gdy w opisie nie ma takiej listy."""
    out: list[tuple[datetime, str]] = []
    for li in re.findall(r"<li[^>]*>(.*?)</li>", content_html or "", flags=re.DOTALL | re.IGNORECASE):
        m = _SCHEDULE_ITEM.match(clean(re.sub(r"<[^>]+>", " ", li)))
        if not m:
            continue
        month = MONTHS[m[2].lower()]
        year = int(m[3]) if m[3] else start.year + (1 if month < start.month else 0)  # lista z grudnia na styczeń przechodzi na następny rok
        try:
            when = datetime(year, month, int(m[1]), int(m[4]), int(m[5]), tzinfo=TZ)
        except ValueError:
            continue
        label = clean(m[6]).strip(" –—-:")
        if label:
            out.append((when, label))
    return out


_WEEKDAYS = r"(?:poniedziałek|poniedzialek|wtorek|środę|srodę|środa|sroda|czwartek|piątek|piatek|sobotę|sobote|niedzielę|niedziele)"
# „w czwartek, 24 września, w godzinach 17:00–18:30” albo „w sobotę 9 stycznia o godz. 10.00”
_DATED_PHRASE = re.compile(
    r"\b" + _WEEKDAYS + r",?\s+(\d{1,2})\s+(" + "|".join(MONTHS) + r")(?:\s+(\d{4}))?[\s,]*"
    r"(?:w\s+godzinach|o\s+godzinie|o\s+godz\.?|godz\.?|od\s+godz\.?|o)?\s*(\d{1,2})[.:](\d{2})"
    r"(?:\s*[–—-]\s*(\d{1,2})[.:](\d{2}))?",
    re.IGNORECASE,
)


def guess_dates(item: dict, content_html: str, now: datetime) -> tuple[datetime | None, datetime | None, bool]:
    """Termin wydarzenia, gdy redakcja zostawiła pole daty puste, a datę wpisała tylko w tekście.

    Tak było z seansem „Tu Kino we wrześniu” (data tylko w opisie: „w czwartek, 24 września, w godzinach 17:00–18:30”).
    Bierzemy albo harmonogram z listy w opisie, albo jedną frazę „dzień tygodnia + data + godzina”. Frazę zaraz po słowie
    „zapisy” pomijamy, bo to termin ruszenia zapisów, a nie samo wydarzenie. Zwraca (początek, koniec, czy_jest_godzina)."""
    posted = now
    raw = str(item.get("date") or "")
    if re.match(r"\d{4}-\d{2}-\d{2}", raw):
        posted = datetime(int(raw[:4]), int(raw[5:7]), int(raw[8:10]), tzinfo=TZ)
    schedule = parse_schedule(content_html, posted)
    if len(schedule) >= 2:
        times = [w for w, _ in schedule]
        return min(times), max(times), True
    text = _plain(content_html)
    for m in _DATED_PHRASE.finditer(text):
        if "zapis" in text[max(0, m.start() - 60):m.start()].lower():
            continue
        month = MONTHS[m[2].lower()]
        year = int(m[3]) if m[3] else posted.year
        try:
            start = datetime(year, month, int(m[1]), int(m[4]), int(m[5]), tzinfo=TZ)
        except ValueError:
            continue
        if not m[3] and start < posted.replace(hour=0, minute=0) - timedelta(days=3):
            start = start.replace(year=year + 1)  # wpis z grudnia zapowiada seans w styczniu
        end = None
        if m[6]:
            try:
                end = start.replace(hour=int(m[6]), minute=int(m[7]))
            except ValueError:
                end = None
        return start, end, True
    return None, None, False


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
        content_html = (it.get("content") or {}).get("rendered", "")
        start, has_time = _dt(meta.get("pimbp_event_date"), meta.get("pimbp_event_hour"))
        if start is None:  # pole daty puste: szukamy terminu w tekście wpisu
            start, end, has_time = guess_dates(it, content_html, now)
            if start is None:
                continue
        else:
            end, _ = _dt(meta.get("pimbp_event_date_end") or meta.get("pimbp_event_date"), meta.get("pimbp_event_hour_end"))
        if (end or start) < now.replace(hour=0, minute=0):
            continue
        title = clean(it.get("title", {}).get("rendered", ""))
        description = _plain(it.get("excerpt", {}).get("rendered", ""))[:400]
        if not description:  # bez zajawki bierzemy pierwszy akapit opisu
            first = re.search(r"<p[^>]*>(.*?)</p>", content_html, flags=re.DOTALL | re.IGNORECASE)
            description = _plain(first[1])[:300] if first else ""
        branch_ids = [int(b) for b in meta.get("events_to_branches_to", []) if str(b).isdigit()]
        venue = clean(meta.get("pimbp_event_alternative_location_name")) or next(
            (branches[b] for b in branch_ids if b in branches), "Biblioteka"
        )
        address = clean(meta.get("pimbp_event_alternative_location_address")) or None
        admission = (meta.get("pimbp_event_admission_type") or "").lower()
        details = _plain(meta.get("pimbp_event_admission_details"))
        # „limited”: wstęp wolny, ale z zapisami i ograniczoną liczbą miejsc (tak pisze strona wydarzenia)
        free = {"free": True, "paid": False, "limited": True}.get(admission)
        if free is None:
            free = detect_free(details or description)
        if admission == "limited" and details:
            description = clean(f"{description} {details}")[:500]
        cat_names = [categories[c] for c in it.get("kategoria_wydarzenia", []) if c in categories]
        schedule = parse_schedule(content_html, start)
        if len(schedule) >= 2:
            # cykl z harmonogramem: każdy termin to osobne wydarzenie, a wpis z zakresem dat zastępujemy nimi
            for when, label in schedule:
                if when < now.replace(hour=0, minute=0):
                    continue
                events.append(
                    Event(
                        title=label,
                        start=when,
                        has_time=True,
                        source="biblioteka",
                        url=it.get("link", ""),
                        venue=venue,
                        address=address,
                        district=detect_district(venue, address),
                        categories=classify(f"{label} {title}", " ".join(cat_names)),
                        free=free,
                        price=details or None if free is False else None,
                        description=description,
                    )
                )
            continue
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
