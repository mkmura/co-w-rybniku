"""Edukatorium Juliusz – https://www.juliusz.eu/news/wydarzenia

Lista „Aktualności” jest zwykłym HTML-em (bez skryptu). Każde wydarzenie to nagłówek h2 z odnośnikiem,
a pod nim akapit z datą w <strong> (czasem z godzinami po dacie). Pozycje bez daty (np. „Pamięć Juliusza”)
pomijamy. Szczegóły są na podstronie: opis w akapitach, a w <sub> czas trwania, odbiorcy, cena i zapisy.
Strona nie ma kalendarza ani iCal, a lista bywa pusta („No news.”), więc pusty wynik jest normalny.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district, detect_free, sentence_case
from .base import Source

BASE = "https://www.juliusz.eu"
LIST_URL = BASE + "/news/wydarzenia"
VENUE = "Edukatorium Juliusz"
ADDRESS = "ul. Klasztorna 11"
DISTRICT = "Śródmieście"
MAX_PAGES = 30

# 17.12.2026 – 10.01.2027 | 19.01.2027-29.01.2027 | 19-29.01.2027 | 28.12-02.01.2027 | 19.01.2027
DATES = re.compile(
    r"(?:(?P<a1>\d{1,2})\.(?P<am1>\d{2})\.(?P<ay1>\d{4})\s*[-–]\s*(?P<a2>\d{1,2})\.(?P<am2>\d{2})\.(?P<ay2>\d{4})"
    r"|(?P<b1>\d{1,2})\s*[-–]\s*(?P<b2>\d{1,2})\.(?P<bm>\d{2})\.(?P<by>\d{4})"
    r"|(?P<c1>\d{1,2})\.(?P<cm1>\d{2})\s*[-–]\s*(?P<c2>\d{1,2})\.(?P<cm2>\d{2})\.(?P<cy>\d{4})"
    r"|(?P<d>\d{1,2})\.(?P<dm>\d{2})\.(?P<dy>\d{4}))"
)
TIME = re.compile(r"godz\.?\s*(?:od\s*)?(\d{1,2})[:.](\d{2})(?:\s*[-–]\s*(?:do\s*)?(\d{1,2})[:.](\d{2}))?", re.I)
PRICE = re.compile(r"^\d{1,4}(?:[.,]\d{1,2})?\s*zł\b", re.I)


@dataclass
class ListItem:
    title: str
    url: str
    date_text: str  # akapit z datą, np. „19.01.2027-29.01.2027, godz. od 9.00-13.00”
    summary: str


def parse_dates(text: str) -> tuple[tuple[int, int, int], tuple[int, int, int]] | None:
    m = DATES.search(text or "")
    if not m:
        return None
    try:
        if m.group("a1"):
            first = (int(m.group("ay1")), int(m.group("am1")), int(m.group("a1")))
            last = (int(m.group("ay2")), int(m.group("am2")), int(m.group("a2")))
        elif m.group("b1"):
            y, mo = int(m.group("by")), int(m.group("bm"))
            first, last = (y, mo, int(m.group("b1"))), (y, mo, int(m.group("b2")))
        elif m.group("c1"):
            ey, em = int(m.group("cy")), int(m.group("cm2"))
            sm = int(m.group("cm1"))
            first = (ey - 1 if sm > em else ey, sm, int(m.group("c1")))
            last = (ey, em, int(m.group("c2")))
        else:
            first = last = (int(m.group("dy")), int(m.group("dm")), int(m.group("d")))
        date(*first), date(*last)  # czy daty istnieją
    except (ValueError, TypeError):
        return None
    return first, last


def _title(text: str) -> str:
    t = sentence_case(text)
    return re.sub(r"(\.\s+)([a-ząćęłńóśźż])", lambda m: m.group(1) + m.group(2).upper(), t)


def _date_paragraph(box) -> tuple[str, object] | None:
    """Pierwszy akapit z <strong>, w którym jest data."""
    for p in box.find_all("p"):
        strong = p.find("strong")
        if strong is not None and parse_dates(strong.get_text()):
            return clean(p.get_text(" ")), p
    return None


def parse_list(html: str) -> list[ListItem]:
    soup = BeautifulSoup(html, "html.parser")
    items: list[ListItem] = []
    seen: set[str] = set()
    for h2 in soup.find_all("h2"):
        a = h2.find("a", href=True)
        if a is None:
            continue
        box = h2.parent
        while box is not None and _date_paragraph(box) is None and box.parent is not None and len(box.parent.find_all("h2")) == 1:
            box = box.parent  # data bywa o poziom wyżej niż nagłówek
        found = _date_paragraph(box) if box is not None else None
        if found is None:
            continue
        url = urljoin(BASE + "/", a["href"])
        if url in seen:
            continue
        seen.add(url)
        date_text, p = found
        following = [clean(x.get_text(" ")) for x in p.find_next_siblings("p")]
        summary = next((t for t in following if t and t.lower() != "sprawdź"), "")
        items.append(ListItem(clean(a.get_text()), url, date_text, summary))
    return items


def parse_detail(html: str) -> dict:
    """Opis, odbiorcy, czas trwania, cena i zapisy z podstrony wydarzenia."""
    soup = BeautifulSoup(html, "html.parser")
    og_img = soup.find("meta", property="og:image")
    out: dict = {"image": og_img["content"] if og_img and og_img.get("content", "").startswith("http") else None,
                 "description": "", "audience": "", "duration": "", "price": "", "signup": "", "note": ""}
    title_h2 = next((h for h in soup.find_all("h2") if h.find("a") is None and "zainteresuje" not in h.get_text().lower()), None)
    if title_h2 is None:
        return out
    box = title_h2.parent
    subs = [clean(s.get_text(" ")) for s in box.find_all("sub")]
    for s in subs:
        low = s.lower()
        if not s:
            continue
        if PRICE.match(s) or low in {"bezpłatnie", "wstęp wolny", "bezpłatne"}:
            out["price"] = s
        elif re.match(r"^\d+\s*min", low):
            out["duration"] = s
        elif low.startswith("zapisy"):
            out["signup"] = clean(re.sub(r"^zapisy\s*\|?\s*", "", s, flags=re.I))
        elif re.search(r"\b(wieku|dzieci|młodzież|dorosł|rodzin)", low):
            out["audience"] = s
        else:
            out["note"] = (out["note"] + " " + s).strip()
    sub_text = {t for t in subs}
    paras = []
    for p in box.find_all("p"):
        if p.find("sub") is not None or p.find("strong") is not None and parse_dates(p.find("strong").get_text()):
            continue
        t = clean(p.get_text(" "))
        if t and t not in sub_text:
            paras.append(t)
    out["description"] = " ".join(paras)
    return out


def build_event(item: ListItem, detail: dict | None = None) -> Event | None:
    dates = parse_dates(item.date_text)
    if dates is None:
        return None
    first, last = dates
    t = TIME.search(item.date_text)
    hm = (int(t.group(1)), int(t.group(2))) if t else None
    end_hm = (int(t.group(3)), int(t.group(4))) if t and t.group(3) else None
    try:
        start = datetime(*first, *(hm or (0, 0)), tzinfo=TZ)
        if end_hm:
            end = datetime(*last, *end_hm, tzinfo=TZ)
        elif last != first:
            end = datetime(*last, 23, 59, tzinfo=TZ)
        else:
            end = None
    except ValueError:
        return None
    if end is not None and end <= start:
        end = None
    detail = detail or {}
    title = _title(item.title)
    facts = []
    if detail.get("audience"):
        facts.append("Dla: " + detail["audience"] + ".")
    if detail.get("duration"):
        facts.append("Czas: " + detail["duration"] + ".")
    if detail.get("signup"):
        facts.append("Zapisy: " + detail["signup"] + ".")
    if detail.get("note"):
        facts.append(detail["note"][:80].rstrip(".") + ".")
    body = detail.get("description") or item.summary
    description = clean(" ".join(facts + [body]))[:400]
    price = detail.get("price") or None
    text_for_cats = " ".join([title, item.summary, body])
    categories = [c for c in classify(title, item.summary, body) if c != "Inne"]
    if "Wystawy" in categories and "Jarmarki i festyny" in categories:
        categories.remove("Jarmarki i festyny")  # „piernik” nie robi z wystawy jarmarku
    if re.search(r"\bdzieci|\bdzieci\w*\b", (detail.get("audience", "") + " " + text_for_cats).lower()) and "Dla dzieci" not in categories:
        categories.append("Dla dzieci")
    return Event(
        title=title,
        start=start,
        end=end,
        has_time=hm is not None,
        source="juliusz",
        url=item.url,
        venue=VENUE,
        address=ADDRESS,
        district=detect_district(VENUE, ADDRESS) or DISTRICT,
        categories=categories or ["Inne"],
        free=detect_free(" ".join([price or "", title, body[:200]])) if price else detect_free(" ".join([title, body[:200]])),
        price=price[:80] if price else None,
        image=detail.get("image"),
        description=description,
    )


class Juliusz(Source):
    key = "juliusz"
    label = "Edukatorium Juliusz"
    url = LIST_URL
    priority = 62

    def fetch(self, now: datetime) -> list[Event]:
        items = parse_list(http.get_text(LIST_URL))[:MAX_PAGES]
        events: list[Event] = []
        for item in items:
            try:
                detail = parse_detail(http.get_text(item.url))
            except Exception:
                detail = {}  # lista wystarczy na tytuł i datę
            ev = build_event(item, detail)
            if ev is not None:
                events.append(ev)
        today = now.replace(hour=0, minute=0)
        return [e for e in events if (e.end or e.start) >= today]
