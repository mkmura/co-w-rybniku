"""Zabytkowa Kopalnia Ignacy – https://www.kopalniaignacy.pl

Lista /wydarzenia/ jest ładowana skryptem, a API WordPressa jest zamknięte dla niezalogowanych
(rest_not_logged_in), więc tamtędy nie idziemy. Zamiast tego:
1. czytamy publiczną mapę strony (Yoast): zki_events-sitemap.xml, z adresami i datą zmiany,
2. pobieramy tylko ostatnio zmieniane strony wydarzeń (nowsze niż ~8 miesięcy, max 80),
3. z każdej strony czytamy nagłówek z datą („19.12.2026 (SOBOTA) GODZ. 17.30 / Spotkanie”),
   miejsce, bilety i opis (meta og:description).
Robots.txt zezwala na wszystko, a identyfikujemy się w User-Agent. Zapytań jest kilkadziesiąt dziennie.
"""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

BASE = "https://www.kopalniaignacy.pl"
SITEMAP = BASE + "/zki_events-sitemap.xml"
VENUE = "Zabytkowa Kopalnia Ignacy"
ADDRESS = "ul. I. Mościckiego 3"
DISTRICT = "Niewiadom"
WINDOW_DAYS = 240
MAX_PAGES = 80

# kategoria z nagłówka strony → nasze kategorie
TYPE_TO_CATEGORIES = {
    "koncert": ["Koncerty"],
    "spektakl": ["Teatr i kabaret"],
    "wystawa": ["Wystawy"],
    "półkolonie": ["Dla dzieci"],
    "polkolonie": ["Dla dzieci"],
    "warsztaty": ["Warsztaty"],
    "rekreacja": [],
    "spotkanie": [],
    "inne": [],
}

# 06-08.11.2026 | 28.12-02.01.2027 | 28.12.2026-02.01.2027 | 19.12.2026
HEADER = re.compile(
    r"^\s*(?:"
    r"(?P<d1>\d{1,2})\s*[-–]\s*(?P<d2>\d{1,2})\.(?P<m>\d{2})\.(?P<y>\d{4})"
    r"|(?P<ad1>\d{1,2})\.(?P<am1>\d{2})(?:\.(?P<ay1>\d{4}))?\s*[-–]\s*(?P<ad2>\d{1,2})\.(?P<am2>\d{2})\.(?P<ay2>\d{4})"
    r"|(?P<sd>\d{1,2})\.(?P<sm>\d{2})\.(?P<sy>\d{4})"
    r")(?P<rest>.*?)(?:\s+/\s+(?P<kind>[^/]+))?\s*$"
)
TIME = re.compile(r"GODZ\.?\s*(\d{1,2})[:.](\d{2})(?:\s*[-–]\s*(\d{1,2})[:.](\d{2}))?", re.I)
LABEL = re.compile(r"^(Termin|Miejsce|Bilety|Cena|Wstęp)\s*:\s*(.*)$", re.I)


def parse_sitemap(xml: str, now: datetime) -> list[tuple[str, datetime]]:
    """Adresy stron wydarzeń zmienianych w ostatnich WINDOW_DAYS dniach, od najnowszych."""
    items: list[tuple[str, datetime]] = []
    for block in xml.split("<url>")[1:]:
        loc = re.search(r"<loc>\s*([^<\s]+)\s*</loc>", block)
        mod = re.search(r"<lastmod>\s*([^<\s]+)\s*</lastmod>", block)
        if not loc or "/wydarzenia/" not in loc.group(1) or loc.group(1).rstrip("/").endswith("/wydarzenia"):
            continue
        try:
            lastmod = datetime.fromisoformat(mod.group(1)) if mod else now
        except ValueError:
            lastmod = now
        if lastmod.tzinfo is None:
            lastmod = lastmod.replace(tzinfo=TZ)
        if lastmod >= now - timedelta(days=WINDOW_DAYS):
            items.append((loc.group(1), lastmod))
    items.sort(key=lambda x: x[1], reverse=True)
    return items[:MAX_PAGES]


def _labeled(lines: list[str], label: str) -> str:
    """Wartość po etykiecie („Miejsce: …”), także gdy leży w następnej linii."""
    for i, line in enumerate(lines):
        m = LABEL.match(line)
        if m and m.group(1).lower() == label.lower():
            value = m.group(2).strip()
            if not value and i + 1 < len(lines):
                value = lines[i + 1]
            return value
    return ""


def _dt(y: int, mo: int, d: int, hm: tuple[int, int] | None, end_of_day: bool = False) -> datetime:
    if hm:
        return datetime(y, mo, d, hm[0], hm[1], tzinfo=TZ)
    return datetime(y, mo, d, 23, 59, tzinfo=TZ) if end_of_day else datetime(y, mo, d, 0, 0, tzinfo=TZ)


def parse_event_page(html: str, url: str, today: date | None = None) -> Event | None:
    soup = BeautifulSoup(html, "html.parser")
    lines = [clean(t) for t in soup.get_text("\n").split("\n")]
    lines = [t for t in lines if t]

    m = next((HEADER.match(line) for line in lines if HEADER.match(line)), None)
    if m is None:
        return None
    kind = (m.group("kind") or "").strip()
    rest = m.group("rest") or ""

    try:
        if m.group("d1"):  # 06-08.11.2026
            y, mo = int(m.group("y")), int(m.group("m"))
            first, last = (y, mo, int(m.group("d1"))), (y, mo, int(m.group("d2")))
        elif m.group("ad1"):  # 28.12(.2026) - 02.01.2027
            ey, em, ed = int(m.group("ay2")), int(m.group("am2")), int(m.group("ad2"))
            sm, sd = int(m.group("am1")), int(m.group("ad1"))
            sy = int(m.group("ay1")) if m.group("ay1") else (ey - 1 if sm > em else ey)
            first, last = (sy, sm, sd), (ey, em, ed)
        else:  # jedna data
            first = last = (int(m.group("sy")), int(m.group("sm")), int(m.group("sd")))
    except (ValueError, TypeError):
        return None

    t = TIME.search(rest)
    hm = (int(t.group(1)), int(t.group(2))) if t else None
    end_hm = (int(t.group(3)), int(t.group(4))) if t and t.group(3) else None
    try:
        start = _dt(*first, hm)
        multi = last != first
        if multi:
            end = _dt(*last, None, end_of_day=True)
        elif end_hm:
            end = _dt(*last, end_hm)
        else:
            end = None
    except ValueError:
        return None
    if end is not None and end <= start:
        end = None

    h1 = soup.find("h1")
    title = clean(h1.get_text()) if h1 else ""
    if not title:
        og = soup.find("meta", property="og:title")
        title = clean(og["content"]).split("|")[0].strip() if og and og.get("content") else ""
    if not title:
        return None

    og_desc = soup.find("meta", property="og:description")
    description = clean(og_desc["content"]) if og_desc and og_desc.get("content") else ""
    og_img = soup.find("meta", property="og:image")
    image = og_img["content"] if og_img and og_img.get("content", "").startswith("http") else None

    place = _labeled(lines, "Miejsce")
    venue, address = VENUE, ADDRESS
    if place:
        place = re.sub(r"\s+w\s+Rybniku\b", "", place)
        v, _, a = (p.strip() for p in place.partition(","))
        if v:
            venue, address = v, (a or ADDRESS)
    tickets = _labeled(lines, "Bilety") or _labeled(lines, "Cena")
    entry = _labeled(lines, "Wstęp")

    ticket_url = None
    for a in soup.find_all("a", href=True):
        if "bilet" in clean(a.get_text()).lower() and a["href"].startswith("http") and "kopalniaignacy.pl" not in a["href"]:
            ticket_url = a["href"]
            break

    free = detect_free(" ".join([title, description, tickets, entry]))
    price = tickets or None

    categories: list[str] = []
    for part in kind.split(","):
        for c in TYPE_TO_CATEGORIES.get(part.strip().lower(), []):
            if c not in categories:
                categories.append(c)
    for c in classify(title, description):
        if c != "Inne" and c not in categories:
            categories.append(c)

    ev = Event(
        title=title,
        start=start,
        end=end,
        has_time=hm is not None,
        source="kopalnia_ignacy",
        url=url,
        venue=venue,
        address=address,
        district=detect_district(venue, address) or DISTRICT,
        categories=categories or ["Inne"],
        free=free,
        price=price[:80] if price else None,
        image=image,
        description=description[:400],
        ticket_url=ticket_url,
    )
    return ev


class KopalniaIgnacy(Source):
    key = "kopalnia_ignacy"
    label = "Zabytkowa Kopalnia Ignacy"
    url = BASE + "/wydarzenia/"
    priority = 65

    def fetch(self, now: datetime) -> list[Event]:
        pages = parse_sitemap(http.get_text(SITEMAP), now)
        events: list[Event] = []
        failures = 0
        for url, _ in pages:
            try:
                ev = parse_event_page(http.get_text(url), url)
            except Exception:
                failures += 1
                continue
            if ev is not None:
                events.append(ev)
        if pages and failures == len(pages):
            raise RuntimeError(f"nie udało się pobrać żadnej z {len(pages)} stron wydarzeń")
        today = now.replace(hour=0, minute=0)
        return [e for e in events if (e.end or e.start) >= today]
