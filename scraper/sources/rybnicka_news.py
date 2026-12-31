"""Gazeta Rybnicka (rybnicka.eu), wiadomości: wydarzenia, których nie ma w kalendarzach instytucji.

Centra handlowe, firmy, stowarzyszenia i parafie nie mają kalendarza, który dałoby się czytać, ale zapraszają
na swoje imprezy w wiadomościach (często jako artykuł sponsorowany w dziale „Biznes”). Czytamy kanał RSS
i pierwszą stronę działów „Biznes” oraz „Kultura i rozrywka”, a z artykułu bierzemy datę, godziny i miejsce.

To jest zgadywanie z tekstu, więc ostrożne: artykuł musi brzmieć jak zaproszenie (zaprasza, kiermasz, koncert),
mieć datę w przyszłości w tytule albo na początku tekstu i nie dotyczyć instytucji, które mają własne źródło.
Wynik ma niski priorytet i adnotację, żeby sprawdzić szczegóły w artykule.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import http
from ..model import TZ, Event
from ..textutil import classify, clean, detect_district
from .base import Source

BASE = "https://www.rybnicka.eu"
FEEDS = [BASE + "/rss"]
LISTS = [BASE + "/aktualnosci/biznes", BASE + "/aktualnosci/kultura-i-rozrywka"]
MAX_ARTICLES = 40

ARTICLE_HREF = re.compile(r"/aktualnosci/[\w-]+/[^/\s?#]+/idn:(\d+)")
MONTHS = {"stycznia": 1, "lutego": 2, "marca": 3, "kwietnia": 4, "maja": 5, "czerwca": 6, "lipca": 7,
          "sierpnia": 8, "września": 9, "października": 10, "listopada": 11, "grudnia": 12}
_M = "(" + "|".join(MONTHS) + ")"
DATE_RE = re.compile(
    rf"(?P<cd1>\d{{1,2}})\s+(?P<cm1>{_M})\s*(?:[-–]|do)\s*(?P<cd2>\d{{1,2}})\s+(?P<cm2>{_M})(?:\s+(?P<cy>\d{{4}}))?"
    rf"|(?:od\s+)?(?P<rd1>\d{{1,2}})\s*(?:[-–]|do|i)\s*(?P<rd2>\d{{1,2}})\s+(?P<rm>{_M})(?:\s+(?P<ry>\d{{4}}))?"
    rf"|(?P<sd>\d{{1,2}})\s+(?P<sm>{_M})(?:\s+(?P<sy>\d{{4}}))?"
    r"|(?P<nd>\d{1,2})\.(?P<nm>\d{2})\.(?P<ny>\d{4})",
    re.I,
)
TIME_RANGE = re.compile(r"(?<![\d.:])(\d{1,2})[:.](\d{2})\s*(?:[-–]|do)\s*(\d{1,2})[:.](\d{2})(?![\d.])")
TIME_KEYWORD = re.compile(
    r"godz(?:ina|inach|\.)?\s*(?:od\s*)?(\d{1,2})(?:[:.](\d{2}))?(?:\s*(?:[-–]|do)\s*(\d{1,2})(?:[:.](\d{2}))?)?", re.I)
# „po mszy o 17.00”, „o godz. 18.00”, „o 11.30”: godzina bez słowa „godzina” przy dacie
TIME_AT = re.compile(r"(?<![\d.:])\bo\s+(?:godz(?:ina|\.)?\s*)?(\d{1,2})[:.](\d{2})(?![\d.:])", re.I)
EVENT_RE = re.compile(
    r"zaprasz|event|koncert|kiermasz|jarmark|festyn|warsztat|spotkani|wystaw|spektakl|premier|turniej|bieg\b|"
    r"imprez|mikołaj|pokaz|otwarci|dzie[ńn] otwart|kolęd|rodzin|dla dzieci|atrakcj|konkurs", re.I)
NOT_EVENT_RE = re.compile(r"wniosk|nabór|konsultacj|sesj[aię]|rozkład|utrudnieni|przetarg|wyniki|odbył|za nami|zbudowali", re.I)
# instytucje, które mają własne źródło: ich wydarzenia są już w kalendarzu
COVERED_RE = re.compile(r"ignacy|ignacego|teatr ziemi|dom[a-z]* kultury|\bmok\b|biblioteki|biblioteka|juliusz|galeri\w* rzeczna|muzeum", re.I)
FREE_RE = re.compile(r"wst[eę]p\s*(?::\s*)?(wolny|bezp[łl]atny)|wej[sś]cie\s+(wolne|bezp[łl]atne)|wolny\s+wst[eę]p", re.I)
VENUES = [
    (re.compile(r"park handlowy s1|\bS1\b"), "Park Handlowy S1", "ul. Żorska 2"),
    (re.compile(r"focus park"), "Focus Park Rybnik", "ul. Bolesława Chrobrego 1"),
]


@dataclass
class Article:
    title: str
    url: str
    published: datetime | None = None
    summary: str = ""


def _article_id(url: str) -> str | None:
    m = ARTICLE_HREF.search(url)
    return m.group(1) if m else None


def parse_rss(xml: str) -> list[Article]:
    try:
        root = ET.fromstring(xml.encode("utf-8") if isinstance(xml, str) else xml)
    except ET.ParseError:
        return []
    out = []
    for item in root.iter("item"):
        title, link = clean(item.findtext("title")), clean(item.findtext("link"))
        if not title or not _article_id(link):
            continue
        try:
            published = parsedate_to_datetime(item.findtext("pubDate") or "")
        except (TypeError, ValueError):
            published = None
        out.append(Article(title, link, published, clean(BeautifulSoup(item.findtext("description") or "", "html.parser").get_text(" "))))
    return out


def parse_list(html: str) -> list[Article]:
    """Wszystkie odnośniki do artykułów: układ listy nie ma znaczenia, liczy się adres z numerem „idn:”."""
    soup = BeautifulSoup(html, "html.parser")
    best: dict[str, Article] = {}
    for a in soup.find_all("a", href=True):
        url = urljoin(BASE + "/", a["href"].split("#")[0])
        aid = _article_id(url)
        if not aid:
            continue
        text = clean(a.get_text(" "))
        if aid not in best or len(text) > len(best[aid].title):
            best[aid] = Article(text, url)
    return [x for x in best.values() if len(x.title) > 8]


def parse_article(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.find("article") or soup
    paras = [clean(p.get_text(" ")) for p in root.find_all("p")]
    paras = [p for p in paras if len(p) > 25]
    h1 = soup.find("h1")
    return {
        "title": clean(h1.get_text(" ")) if h1 else "",
        "paragraphs": paras[:12],
        "sponsored": "artykuł sponsorowany" in soup.get_text(" ").lower(),
    }


def _year_for(month: int, day: int, today: date) -> int:
    try:
        candidate = date(today.year, month, day)
    except ValueError:
        return today.year
    return today.year + 1 if candidate < today - timedelta(days=60) else today.year


def find_dates(text: str, today: date) -> list[tuple[date, date]]:
    """Daty z tekstu w kolejności występowania: (początek, koniec). Dzień bez roku dostaje najbliższy sensowny rok."""
    out: list[tuple[date, date]] = []
    for m in DATE_RE.finditer(text or ""):
        g = m.groupdict()
        try:
            if g["cd1"]:
                m1, m2 = MONTHS[g["cm1"].lower()], MONTHS[g["cm2"].lower()]
                y1 = int(g["cy"]) if g["cy"] else _year_for(m1, int(g["cd1"]), today)
                first = date(y1, m1, int(g["cd1"]))
                last = date(y1 + (1 if m2 < m1 else 0), m2, int(g["cd2"]))
            elif g["rd1"]:
                mo = MONTHS[g["rm"].lower()]
                y = int(g["ry"]) if g["ry"] else _year_for(mo, int(g["rd1"]), today)
                first, last = date(y, mo, int(g["rd1"])), date(y, mo, int(g["rd2"]))
            elif g["sd"]:
                mo = MONTHS[g["sm"].lower()]
                y = int(g["sy"]) if g["sy"] else _year_for(mo, int(g["sd"]), today)
                first = last = date(y, mo, int(g["sd"]))
            else:
                first = last = date(int(g["ny"]), int(g["nm"]), int(g["nd"]))
        except ValueError:
            continue
        if last < first or (last - first).days > 60:
            continue
        out.append((first, last))
    return out


def find_times(text: str) -> tuple[tuple[int, int], tuple[int, int] | None] | None:
    m = TIME_RANGE.search(text or "")
    if m and int(m.group(1)) < 24 and int(m.group(3)) < 24:
        return (int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))
    k = TIME_KEYWORD.search(text or "")
    if k and int(k.group(1)) < 24:
        start = (int(k.group(1)), int(k.group(2) or 0))
        end = (int(k.group(3)), int(k.group(4) or 0)) if k.group(3) and int(k.group(3)) < 24 else None
        return start, end
    return None


def find_times_near_date(text: str, today: date) -> tuple[tuple[int, int], tuple[int, int] | None] | None:
    """Godzina z tego samego zdania co pierwsza przyszła data („3 stycznia, po mszy o 17.00”): artykuł o kilku
    koncertach podaje godzinę przy każdej dacie, a nie jedną na początku. Okno kończy się przed następną datą."""
    text = text or ""
    matches = list(DATE_RE.finditer(text))
    for i, m in enumerate(matches):
        dates = find_dates(m.group(0), today)
        if not dates or dates[0][1] < today:
            continue
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        window = text[m.start(): min(end, m.end() + 140)]
        found = find_times(window)
        if found:
            return found
        at = TIME_AT.search(window)
        if at and 5 <= int(at.group(1)) < 24:
            return (int(at.group(1)), int(at.group(2))), None
        return None  # tylko pierwsza przyszła data wyznacza początek wydarzenia
    return None


def _headline(title: str) -> str:
    t = clean(title)
    if len(t) > 80 and ". " in t:
        t = t.split(". ")[0]
    return t[:110].rstrip(" ,;:")


def build_event(article: Article, body: dict, today: date) -> Event | None:
    title = clean(body.get("title") or article.title)
    lead = " ".join(body.get("paragraphs", [])[:3]) or article.summary
    gate = f"{title} {lead}"
    if NOT_EVENT_RE.search(title) or COVERED_RE.search(title) or not EVENT_RE.search(gate):
        return None
    dates = [d for d in find_dates(title, today) + find_dates(lead, today) if d[1] >= today]
    if not dates:
        return None
    first, last = dates[0]
    times = find_times_near_date(f"{title}. {lead}", today) or find_times(lead)
    start_hm = times[0] if times else (0, 0)
    start = datetime(first.year, first.month, first.day, *start_hm, tzinfo=TZ)
    end = None
    if times and times[1] and first == last:
        end = datetime(last.year, last.month, last.day, *times[1], tzinfo=TZ)
    elif last != first:
        end = datetime(last.year, last.month, last.day, *(times[1] if times and times[1] else (23, 59)), tzinfo=TZ)
    if end is not None and end <= start:
        end = None
    venue, address = next(((name, addr) for rx, name, addr in VENUES if rx.search(gate)), (None, None))
    categories = [c for c in classify(title, lead) if c != "Inne"]
    if re.search(r"dzieci|mikołaj|rodzin", gate, re.I) and "Dla dzieci" not in categories:
        categories.append("Dla dzieci")
    note = "Wykryte automatycznie z artykułu w Gazecie Rybnickiej, więc sprawdź datę i godzinę w źródle."
    if body.get("sponsored"):
        note += " Artykuł sponsorowany."
    return Event(
        title=_headline(title),
        start=start,
        end=end,
        has_time=times is not None,
        source="rybnicka_news",
        url=article.url,
        venue=venue,
        address=address,
        district=detect_district(venue or "", address or "", title),
        categories=categories or ["Inne"],
        free=True if FREE_RE.search(gate) else None,
        description=clean(f"{note} {lead}")[:420],
    )


class RybnickaNews(Source):
    key = "rybnicka_news"
    label = "Gazeta Rybnicka (wiadomości)"
    url = BASE + "/aktualnosci"
    priority = 20

    def fetch(self, now: datetime) -> list[Event]:
        articles: dict[str, Article] = {}
        for url in FEEDS:
            try:
                for a in parse_rss(http.get_text(url)):
                    articles.setdefault(_article_id(a.url), a)
            except Exception:
                continue  # kanał albo dział może chwilowo nie działać: reszta źródeł zostaje
        for url in LISTS:
            try:
                for a in parse_list(http.get_text(url)):
                    articles.setdefault(_article_id(a.url), a)
            except Exception:
                continue
        if not articles:
            raise RuntimeError("rybnicka.eu: ani kanał RSS, ani listy działów nie dały artykułów")
        today = now.date()
        events: list[Event] = []
        for article in list(articles.values())[:MAX_ARTICLES]:
            if COVERED_RE.search(article.title) or NOT_EVENT_RE.search(article.title):
                continue  # nie pobieramy artykułu, który i tak odrzucimy
            try:
                body = parse_article(http.get_text(article.url))
            except Exception:
                body = {}
            ev = build_event(article, body, today)
            if ev is not None:
                events.append(ev)
        return events
