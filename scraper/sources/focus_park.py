"""Focus Park Rybnik (centrum handlowe, ul. Bolesława Chrobrego 1): kalendarz https://focuspark.pl/wydarzenia/

Lista „Najnowsze wydarzenia” to kafelki z tytułem (skróconym), datą w formacie „20.12.2026 r.”, „13-20.12.2026 r.”
albo „19.12-20.12.2025 r.” i odnośnikiem. Pełny tytuł, opis, godziny koncertów i informację o wstępie bierzemy ze
strony wydarzenia. Centrum wrzuca tam też promocje (loterie, karta podarunkowa, aplikacja, godziny otwarcia),
które pomijamy, bo to nie są wydarzenia dla mieszkańców. Data na liście bywa tylko dniem ostatnim (kiermasz
18–20 grudnia ma na liście „20.12.2026”), więc zakres sprawdzamy jeszcze w treści strony.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district
from .base import Source
from .rybnicka_news import FREE_RE, find_dates, find_times

BASE = "https://focuspark.pl"
LIST_URL = BASE + "/wydarzenia/"
VENUE = "Focus Park Rybnik"
ADDRESS = "ul. Bolesława Chrobrego 1"
DISTRICT = "Śródmieście"
MAX_PAGES = 25

EVENT_HREF = re.compile(r"/wydarzenia/[^/?#\s]+/?$")
CARD_DATE = re.compile(
    r"(?:(?P<a1>\d{1,2})\.(?P<am1>\d{1,2})\s*[-–]\s*(?P<a2>\d{1,2})\.(?P<am2>\d{1,2})\.(?P<ay>\d{4})"
    r"|(?P<b1>\d{1,2})\s*[-–]\s*(?P<b2>\d{1,2})\.(?P<bm>\d{1,2})\.(?P<by>\d{4})"
    r"|(?P<c1>\d{1,2})\.(?P<cm>\d{1,2})\.(?P<cy>\d{4}))"
)
PROMO_RE = re.compile(
    r"loteri|kart[aęy] podarunkow|aplikacj|\bapk[aię]\b|wyprzeda|godziny otwarcia|nieczynn|parking|black|czarny pi[ąa]tek|"
    r"kupon|rabat|zakup|prezent(?!y)|okazj", re.I)
# „zaprasza”, „konkurs”, „atrakcje” pasują do każdej reklamy centrum handlowego, więc nie wystarczają
STRONG_RE = re.compile(
    r"koncert|kiermasz|warsztat|spotkani|wystaw|spektakl|mikołaj|pokaz\b|targi|jarmark|festiwal|festyn|turniej|bieg\b|"
    r"spacer|rajd|rajz|kolęd|wyst[eę]p|dla dzieci|dzie[ńn] dziecka|zabaw|quiz|finał|wośp|ryjek|vintage|gaming", re.I)
ABBREV = re.compile(r"\b(?:godz|im|ul|tel|ok|np|św|tys|min|al|pl)\.\s")
FREE_ON_EVENT = re.compile(r"wst[eę]p\s+na\s+(?:wydarzenie|koncert|warsztaty|spotkanie)\s+jest\s+(?:bezp[łl]atny|wolny)", re.I)


@dataclass
class Card:
    title: str
    url: str
    date_text: str


def parse_card_dates(text: str) -> tuple[date, date] | None:
    m = CARD_DATE.search(text or "")
    if not m:
        return None
    g = m.groupdict()
    try:
        if g["a1"]:
            y, m1, m2 = int(g["ay"]), int(g["am1"]), int(g["am2"])
            first = date(y - 1 if m1 > m2 else y, m1, int(g["a1"]))
            last = date(y, m2, int(g["a2"]))
        elif g["b1"]:
            y, mo = int(g["by"]), int(g["bm"])
            first, last = date(y, mo, int(g["b1"])), date(y, mo, int(g["b2"]))
        else:
            first = last = date(int(g["cy"]), int(g["cm"]), int(g["c1"]))
    except ValueError:
        return None
    return (first, last) if last >= first and (last - first).days <= 120 else None


def _link_title(a) -> str:
    head = a.find(["h1", "h2", "h3", "h4", "h5"])
    text = clean(head.get_text(" ")) if head else clean(CARD_DATE.sub("", a.get_text(" ")).replace(" r.", " "))
    return text.strip()


def parse_list(html: str) -> list[Card]:
    """Kafelki: odnośnik do wydarzenia i data z najbliższego otoczenia (układ nie ma znaczenia)."""
    soup = BeautifulSoup(html, "html.parser")
    cards: dict[str, Card] = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(BASE + "/", a["href"].split("#")[0])
        if not EVENT_HREF.search(url.replace(BASE, "")) or not url.startswith(BASE + "/wydarzenia/"):
            continue
        title = _link_title(a)
        box, date_text = a, ""
        for _ in range(4):
            if box is None:
                break
            links = {urljoin(BASE + "/", x["href"].split("#")[0]) for x in box.find_all("a", href=True) if EVENT_HREF.search(x["href"])}
            if len(links) > 1:
                break  # to już kilka kafelków naraz
            found = CARD_DATE.search(clean(box.get_text(" ")))
            if found:
                date_text = found.group(0)
                if not title:
                    head = box.find(["h1", "h2", "h3", "h4", "h5"])
                    title = clean(head.get_text(" ")) if head else title
                break
            box = box.parent
        prev = cards.get(url)
        if prev is None:
            cards[url] = Card(title, url, date_text)
        else:
            if len(title) > len(prev.title):
                prev.title = title
            prev.date_text = prev.date_text or date_text
    return [c for c in cards.values() if c.date_text]


def parse_detail(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    og = soup.find("meta", property="og:image")
    h1 = soup.find("h1")
    root = soup.find("article") or soup.find("main") or soup
    paras = [clean(p.get_text(" ")) for p in root.find_all("p")]
    paras = [p for p in paras if len(p) > 25 and not re.search(r"tel\.|@|godziny otwarcia", p, re.I)]
    return {
        "title": re.sub(r"\s*[-–|]\s*Focus Park\s*$", "", clean(h1.get_text(" ")) if h1 else ""),
        "paragraphs": paras[:14],
        "image": og["content"] if og and og.get("content", "").startswith("http") else None,
    }


def _shorten(paragraphs: list[str], limit: int) -> str:
    """Pełne zdania do limitu znaków; zdania z godziną idą na początek, żeby nie wypadły przy skracaniu."""
    sentences: list[str] = []
    for p in paragraphs:
        guarded = ABBREV.sub(lambda m: m.group(0)[:-1] + "\u0001", p)  # „godz. 16:00” nie kończy zdania
        for sentence in re.split(r"(?<=[.!?])\s+", guarded):
            sentence = sentence.replace("\u0001", " ")
            if sentence and sentence not in sentences:
                sentences.append(sentence)
    timed = [x for x in sentences if re.search(r"godz\.?\s*\d", x, re.I)]
    rest = [x for x in sentences if x not in timed]
    out: list[str] = []
    for sentence in rest[:1] + timed[:1] + rest[1:] + timed[1:]:
        if len(" ".join(out + [sentence])) > limit:
            continue
        out.append(sentence)
    return clean(" ".join(sorted(out, key=sentences.index)))


def build_event(card: Card, detail: dict | None, today: date) -> Event | None:
    dates = parse_card_dates(card.date_text)
    if dates is None:
        return None
    first, last = dates
    if last < today:
        return None
    had_detail = bool(detail)
    detail = detail or {}
    raw_title = clean(detail.get("title") or card.title)
    title = raw_title.rstrip(".… ")
    paras = detail.get("paragraphs", [])
    lead = " ".join(paras[:3])
    gate = f"{title} {lead}"
    if raw_title.endswith(("...", "…")) and not had_detail:
        return None  # kafelek ma skrócony tytuł, a strony wydarzenia nie udało się pobrać: lepiej spróbować przy następnym przebiegu
    if PROMO_RE.search(title) or not STRONG_RE.search(gate):
        return None
    for f, l in find_dates(f"{title} {lead}", date(last.year, last.month, 1)):
        if l == last and f < first:  # w treści pełniejszy zakres niż na liście
            first = f
            break
    times = find_times(lead) if first == last else None
    start = datetime(first.year, first.month, first.day, *(times[0] if times else (0, 0)), tzinfo=TZ)
    end = None
    if first != last:
        end = datetime(last.year, last.month, last.day, 23, 59, tzinfo=TZ)
    elif times and times[1]:
        end = datetime(last.year, last.month, last.day, *times[1], tzinfo=TZ)
    if end is not None and end <= start:
        end = None
    categories = [c for c in classify(title, lead) if c != "Inne"]
    if re.search(r"dzieci|mikołaj|rodzin", gate, re.I) and "Dla dzieci" not in categories:
        categories.append("Dla dzieci")
    free = True if (FREE_ON_EVENT.search(" ".join(paras)) or FREE_RE.search(" ".join(paras))) else None
    description = _shorten(paras, 420)
    return Event(
        title=title[:110],
        start=start,
        end=end,
        has_time=times is not None,
        source="focus_park",
        url=card.url,
        venue=VENUE,
        address=ADDRESS,
        district=detect_district(VENUE, ADDRESS) or DISTRICT,
        categories=categories or ["Inne"],
        free=free,
        image=detail.get("image"),
        description=description,
    )


class FocusPark(Source):
    key = "focus_park"
    label = "Focus Park Rybnik"
    url = LIST_URL
    priority = 55

    def fetch(self, now: datetime) -> list[Event]:
        today = now.date()
        all_cards = parse_list(http.get_text(LIST_URL))
        cards = [c for c in all_cards if (d := parse_card_dates(c.date_text)) and d[1] >= today]
        print(f"  [focus_park] kafelków na liście: {len(all_cards)}, z przyszłą datą: {len(cards)}")
        events: list[Event] = []
        for card in cards[:MAX_PAGES]:
            try:
                detail = parse_detail(http.get_text(card.url))
            except Exception:
                detail = None  # kafelek z listy wystarczy na tytuł i datę
            ev = build_event(card, detail, today)
            if ev is not None:
                events.append(ev)
        return events
