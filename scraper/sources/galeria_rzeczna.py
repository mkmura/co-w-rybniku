"""Galeria Sztuki Rzeczna – https://galeriarzeczna.pl

Strona działa na WordPressie z otwartym API (wp-json). Skąd bierzemy dane:
1. Miesięczny program, np. wpis „Grudzień w Galerii Rzeczna”: linie w stylu
   „<strong>5.12, 11:30</strong> Rodzinna sobota z architekturą<br>opis…”.
2. Cykl „Rodzinne soboty w Rzecznej”: jeden wpis z listą terminów na pół roku
   („Kiedy? 19 grudnia, 9 i 23 stycznia, … | godz. 11:30”).
3. Aktualne wystawy ze strony /wystawy/ (zakres dat, tytuł, autor).
Parsery to funkcje czyste, testowane na zapisanych plikach (tests/fixtures).
"""
from __future__ import annotations

import re
from datetime import date, datetime

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_free
from .base import Source

BASE = "https://galeriarzeczna.pl"
POSTS_URL = BASE + "/wp-json/wp/v2/posts?per_page=15&_fields=link,date,title,content"
VENUE = "Galeria Sztuki Rzeczna"
ADDRESS = "ul. Rzeczna 1"
DISTRICT = "Śródmieście"
HOURS = "Galeria czynna wt–czw 9–17, pt–niedz 11–19, w poniedziałki nieczynna."

MONTHS = {
    "stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6,
    "lipca": 7, "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12,
}
_MONTH_RX = "|".join(MONTHS)

# „4.12, 18:00”, „5.12, 11:30”, „13.12, 9:00”
LINE_START = re.compile(r"^\s*(\d{1,2})\.(\d{1,2})\s*,?\s*(\d{1,2})[:.](\d{2})\s*$")
CYCLE_DATES = re.compile(rf"(\d{{1,2}}(?:\s*(?:,|i)\s*\d{{1,2}})*)\s+({_MONTH_RX})", re.I)
CYCLE_BLOCK = re.compile(r"Kiedy\?\s*(.+?)\s*\|\s*godz\.?\s*(\d{1,2})[:.](\d{2})", re.I | re.S)
PRICE = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*z[łl]", re.I)
BILETYNA = re.compile(r"https://biletyna\.pl/event/view/id/\d+")


def _year_for(day: int, month: int, ref: date) -> int:
    """Rok wydarzenia: wpis z grudnia może zapowiadać styczeń następnego roku."""
    year = ref.year
    if month < ref.month - 6:
        year += 1
    return year


def _split_title(head: str) -> tuple[str, str]:
    """Pierwsze zdanie jako tytuł, reszta jako opis."""
    head = clean(head)
    m = re.search(r"(?<=[a-ząćęłńóśźż\)”\"])\.\s+(?=[A-ZĄĆĘŁŃÓŚŹŻ])", head)
    if m:
        return head[: m.start()].strip(" .–-"), head[m.end():].strip()
    return head.strip(" .–-"), ""


def _paragraph_parts(p) -> tuple[str, str]:
    """Tekst akapitu przed pierwszym <br> i po nim (bez pierwszego pogrubienia z datą)."""
    first = p.find("strong")
    if first is not None:
        first.extract()
    for br in p.find_all("br"):
        br.replace_with("\n")
    text = p.get_text()
    head, _, tail = text.partition("\n")
    return clean(head), clean(tail)


def parse_program(posts: list[dict]) -> list[Event]:
    """Miesięczne programy: akapity zaczynające się od pogrubionej daty i godziny."""
    events: list[Event] = []
    for post in posts:
        ref = datetime.fromisoformat(post["date"]).date()
        soup = BeautifulSoup(post["content"]["rendered"], "html.parser")
        for p in soup.find_all("p"):
            strong = p.find("strong")
            if strong is None:
                continue
            m = LINE_START.match(clean(strong.get_text()))
            if not m:
                continue
            day, month, hour, minute = (int(x) for x in m.groups())
            try:
                start = datetime(_year_for(day, month, ref), month, day, hour, minute, tzinfo=TZ)
            except ValueError:
                continue
            head, tail = _paragraph_parts(p)
            if "zamknięte" in f"{head} {tail}".lower():
                continue  # wydarzenie zamknięte (np. szkolenie dla nauczycieli)
            title, extra = _split_title(head)
            if not title:
                continue
            details = clean(f"{extra} {tail}")
            price = PRICE.search(details)
            free = detect_free(f"{title} {details}")
            if free is None and price:
                free = False  # „25 zł od dziecka, opiekun za darmo” to wciąż zajęcia płatne
            events.append(
                Event(
                    title=title,
                    start=start,
                    has_time=True,
                    source="galeria_rzeczna",
                    url=post["link"],
                    venue=VENUE,
                    address=ADDRESS,
                    district=DISTRICT,
                    categories=classify(title, details),
                    free=free,
                    price=f"{price.group(1)} zł" if price else None,
                    description=details[:400],
                )
            )
    return events


def parse_cycle(posts: list[dict]) -> list[Event]:
    """Wpisy z listą terminów cyklu, np. Rodzinne soboty w Rzecznej."""
    events: list[Event] = []
    for post in posts:
        soup = BeautifulSoup(post["content"]["rendered"], "html.parser")
        text = soup.get_text("\n")
        block = CYCLE_BLOCK.search(text)
        if not block:
            continue
        hour, minute = int(block.group(2)), int(block.group(3))
        ref = datetime.fromisoformat(post["date"]).date()
        title = clean(post["title"]["rendered"]).rstrip("!. ")
        cost = re.search(r"Koszt udziału:\s*([^\n]+)", text)
        details = f"Koszt udziału: {clean(cost.group(1)).rstrip('.')}." if cost else ""
        price = PRICE.search(details)
        link = BILETYNA.search(post["content"]["rendered"])

        year, prev_month = ref.year, ref.month
        for m in CYCLE_DATES.finditer(block.group(1)):
            month = MONTHS[m.group(2).lower()]
            if month < prev_month:
                year += 1  # np. grudzień → styczeń
            prev_month = month
            for day in re.findall(r"\d{1,2}", m.group(1)):
                try:
                    start = datetime(year, month, int(day), hour, minute, tzinfo=TZ)
                except ValueError:
                    continue
                events.append(
                    Event(
                        title=title,
                        start=start,
                        has_time=True,
                        source="galeria_rzeczna",
                        url=post["link"],
                        venue=VENUE,
                        address=ADDRESS,
                        district=DISTRICT,
                        categories=["Dla dzieci", "Warsztaty"],
                        free=False,
                        price=f"{price.group(1)} zł" if price else None,
                        description=details,
                        ticket_url=link.group(0) if link else None,
                    )
                )
    return events


def combine(program: list[Event], cycle: list[Event]) -> list[Event]:
    """Termin z miesięcznego programu ma pierwszeństwo przed tym samym terminem z listy cyklu."""
    have = {e.start for e in program}
    return program + [e for e in cycle if e.start not in have]


_RANGE = re.compile(
    r"^(?:(\d{1,2})\.(\d{1,2})(?:\.(\d{4}))?)?\s*[—–-]\s*(\d{1,2})\.(\d{1,2})\.(\d{4})$|^(\d{1,2})\.(\d{1,2})\.(\d{4})$"
)


def _parse_range(line: str, today: date) -> tuple[date, date] | None:
    m = _RANGE.match(clean(line))
    if not m:
        return None
    if m.group(7):  # jedna data
        d = date(int(m.group(9)), int(m.group(8)), int(m.group(7)))
        return d, d
    end = date(int(m.group(6)), int(m.group(5)), int(m.group(4)))
    if m.group(1):
        year = int(m.group(3)) if m.group(3) else end.year
        start = date(year, int(m.group(2)), int(m.group(1)))
        if start > end:  # „04.12 — 31.01.2027” bez roku początku
            start = start.replace(year=start.year - 1)
    else:
        start = max(today, end) if end < today else today  # „— 30.04.2026”: znamy tylko koniec
    return start, end


def parse_exhibitions(html: str, today: date) -> list[Event]:
    soup = BeautifulSoup(html, "html.parser")
    events: list[Event] = []
    seen: set[str] = set()
    for a in soup.find_all("a", href=re.compile(r"/wystawa/[^/?#]+/?$")):
        article = a.find("article")
        if article is None:
            continue
        lines = [clean(t) for t in article.get_text("\n").split("\n")]
        lines = [t for t in lines if t]
        if len(lines) < 2:
            continue
        rng = _parse_range(lines[0], today)
        if rng is None:
            continue
        start_d, end_d = rng
        if end_d < today or a["href"] in seen:
            continue
        seen.add(a["href"])
        title = lines[1]
        author = lines[2] if len(lines) > 2 else ""
        img = article.find("img")
        image = None
        if img:
            src = img.get("src") or img.get("data-src")
            if src and src.startswith(("http://", "https://")):
                image = src
        description = clean(f"Wystawa: {author}. {HOURS}" if author else HOURS)
        events.append(
            Event(
                title=title,
                start=datetime(start_d.year, start_d.month, start_d.day, 0, 0, tzinfo=TZ),
                end=datetime(end_d.year, end_d.month, end_d.day, 23, 59, tzinfo=TZ),
                has_time=False,
                source="galeria_rzeczna",
                url=a["href"] if a["href"].startswith("http") else BASE + a["href"],
                venue=VENUE,
                address=ADDRESS,
                district=DISTRICT,
                categories=["Wystawy"],
                free=None,
                image=image,
                description=description,
            )
        )
    return events


class GaleriaRzeczna(Source):
    key = "galeria_rzeczna"
    label = "Galeria Sztuki Rzeczna"
    url = BASE
    priority = 65

    def fetch(self, now: datetime) -> list[Event]:
        events: list[Event] = []
        errors: list[Exception] = []

        try:
            posts = http.get_json(POSTS_URL)
            events += combine(parse_program(posts), parse_cycle(posts))
        except Exception as exc:  # jedna część może paść, druga nadal działa
            errors.append(exc)

        try:
            events += parse_exhibitions(http.get_text(BASE + "/wystawy/"), now.date())
        except Exception as exc:
            errors.append(exc)

        if errors and not events:
            raise errors[0]
        today = now.replace(hour=0, minute=0)
        return [e for e in events if (e.end or e.start) >= today]
