"""Miejski Ośrodek Kultury w Żorach – kalendarz: https://mok.zory.pl/wydarzenia-harmonogram.html

To ten sam system (CONCEPT Intermedia) co w MOK Radlin, ale kalendarz Żor miesza w jednej liście wydarzenia
i cotygodniowe zajęcia (ok. 1500 wpisów: kickboxing, joga, zespoły taneczne). Dlatego:
- wpis, który powtarza się w co najmniej 3 różnych dniach okna czasowego, uznajemy za zajęcia stałe;
- zajęcia dla dzieci i młodzieży trafiają do zakładki Zajęcia (z dniem tygodnia i godziną z kalendarza),
  reszta zajęć dla dorosłych jest pomijana, a wydarzenia jednorazowe trafiają do listy wydarzeń.

Wiersz tabeli: Data (z pełną datą w atrybucie title, np. 31-12-2026) | Godzina (bywa jej brak) | Tytuł | Bilet.
Adres wydarzenia jest w onclick wiersza albo w linku.
"""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup, Tag

from .. import http
from ..ages import age_from_text
from ..model import TZ, Course, Event
from ..textutil import classify, clean, detect_free, norm, sentence_case
from .base import CourseSource, Source

BASE = "https://mok.zory.pl"
LIST_URL = BASE + "/wydarzenia-harmonogram.html"
PAGE_URL = BASE + "/wydarzenia-harmonogram-strona-{n}.html"
HORIZON_DAYS = 28  # tyle dni do przodu czytamy kalendarz
MAX_PAGES = 24  # bezpiecznik: ok. 12 wpisów na stronę, a nie chcemy młócić serwera
VENUE = "Miejski Ośrodek Kultury w Żorach"
PROVIDER = "MOK Żory"
RECURRING_FROM = 3  # tyle różnych dni z tym samym tytułem = zajęcia stałe

DATE = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})")
HOURS = re.compile(r"^(?:godzina\s*)?(\d{1,2}):(\d{2})(?:\s*-\s*(\d{1,2}):(\d{2}))?$", re.I)
LABEL = re.compile(r"^(?:data|godzina|tytu[łl]|miejsce|kategori\w+)\s*:?\s+", re.I)
HREF = re.compile(r"location\.href\s*=\s*\(?\s*['\"]([^'\"]+)['\"]")
# Pojedyncze wydarzenia, które mogą się powtarzać kilka razy (cykl koncertów, seansów), nie są zajęciami.
EVENT_WORDS = re.compile(r"koncert|spektakl|kino|seans|wystaw|festiwal|jarmark|\bbal\b|gala|sylwester|recital|przedstawieni|musical|kabaret", re.I)
KIDS_WORDS = re.compile(
    r"dzieci|dzieciom|m[łl]odzie|junior|kids|maluch|przedszk|rodzin|najm[łl]odsz|szkrab|pociech|\bmini\b|nutki|\bbaby\b|dla\s+starszak",
    re.I,
)


@dataclass
class Row:
    day: date
    start: tuple[int, int] | None
    end: tuple[int, int] | None
    title: str
    url: str
    place: str | None = None


def _text(cell: Tag) -> str:
    return LABEL.sub("", clean(cell.get_text(" ")))


def _infer_year(day: int, month: int, today: date) -> date | None:
    """Data bez roku (np. „31.12”): bierzemy rok, w którym wypada najbliżej dzisiaj."""
    best = None
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            cand = date(year, month, day)
        except ValueError:
            continue
        if best is None or abs((cand - today).days) < abs((best - today).days):
            best = cand
    return best


# Pasek stron pod listą („1 2 3 4 5 Liczba wydarzeń: 1483 Następna strona”) bywa wierszem tabeli.
PAGER = re.compile(r"liczba wydarze|nast[ęe]pna strona|ostatnia strona|poprzednia strona", re.I)
# Druga komórka wiersza wydarzenia to rodzaj („Spektakl”, „Koncert”), a nie miejsce.
KIND_WORDS = {"spektakl", "koncert", "wystawa", "film", "kino", "warsztaty", "impreza", "zajęcia", "spotkanie", "konkurs", "turniej", "inne"}
SHORT_DAY = re.compile(r"^\d{1,2}\.\d{1,2}\.?(?:\s*\S{2,3}\.?)?$")  # „31.12 Czw”


def parse_rows(html: str, today: date) -> list[Row]:
    """Komórki rozpoznajemy po zawartości, nie po miejscu: w prawdziwej stronie data bywa w dwóch komórkach
    (z pełną datą w title i widoczna „31.12 Czw”), a godziny czasem brakuje."""
    soup = BeautifulSoup(html, "html.parser")
    rows: list[Row] = []
    seen: set[tuple] = set()
    last_day: date | None = None
    for tr in soup.find_all("tr"):
        if tr.find("a", href=re.compile(r"^/?wydarzenia-\d{4}-\d{2}-\d{2}")):
            continue  # pasek wyboru dnia na górze strony
        cells = tr.find_all("td", recursive=False)
        if len(cells) < 2:
            continue

        m = DATE.search(" ".join(str(c) for c in cells))
        day = date(int(m[3]), int(m[2]), int(m[1])) if m else None
        start = end = None
        parts: list[str] = []
        for c in cells:
            txt = _text(c)
            h = HOURS.match(txt)
            if h:
                start = (int(h[1]), int(h[2]))
                end = (int(h[3]), int(h[4])) if h[3] else None
            elif SHORT_DAY.match(txt):
                if day is None:
                    short = re.match(r"(\d{1,2})\.(\d{1,2})", txt)
                    day = _infer_year(int(short[1]), int(short[2]), today)
            elif txt and txt.lower() not in ("bilet", "kup bilet"):
                parts.append(txt)
        day = day or last_day
        if day is None or not parts or any(PAGER.search(p) for p in parts):
            continue
        last_day = day

        onclick = HREF.search(tr.get("onclick", "") or "")
        link = tr.find("a", href=re.compile(r"wydarzenie-\d+"))
        href = onclick[1] if onclick else (link["href"] if link else "")
        url = href if href.startswith("http") else (BASE + "/" + href.lstrip("/") if href else LIST_URL)
        place = parts[1] if len(parts) > 1 and parts[1].lower() not in KIND_WORDS else None
        key = (day, start, norm(parts[0]))
        if key in seen:  # ten sam wpis bywa na stronie dwa razy
            continue
        seen.add(key)
        rows.append(Row(day, start, end, parts[0], url, place))
    return rows


def split_rows(rows: list[Row]) -> tuple[list[Row], dict[str, list[Row]]]:
    """(wydarzenia jednorazowe, zajęcia stałe pogrupowane po tytule)."""
    groups: dict[str, list[Row]] = defaultdict(list)
    for r in rows:
        groups[norm(r.title)].append(r)
    events: list[Row] = []
    classes: dict[str, list[Row]] = {}
    for key, group in groups.items():
        days = {r.day for r in group}
        if len(days) >= RECURRING_FROM and not EVENT_WORDS.search(group[0].title):
            classes[key] = group
        else:
            events.extend(group)
    return events, classes


def build_event(r: Row) -> Event:
    title = sentence_case(r.title)
    start = datetime(r.day.year, r.day.month, r.day.day, *(r.start or (0, 0)), tzinfo=TZ)
    end = datetime(r.day.year, r.day.month, r.day.day, *r.end, tzinfo=TZ) if r.end else None
    if end and end <= start:
        end = None
    return Event(
        title=title,
        start=start,
        end=end,
        has_time=r.start is not None,
        source="mok_zory",
        url=r.url,
        venue=sentence_case(r.place) if r.place else VENUE,
        address=None,
        district=None,
        city="Żory",
        categories=classify(title),
        free=detect_free(title),
    )


def build_course(group: list[Row]) -> Course | None:
    """Zajęcia stałe dla dzieci: dzień tygodnia i godzina z najczęstszych terminów w oknie czasowym."""
    title = sentence_case(group[0].title)
    if not KIDS_WORDS.search(title):
        return None
    by_day: dict[int, Counter] = defaultdict(Counter)
    for r in group:
        by_day[r.day.weekday()][(r.start, r.end)] += 1
    schedule = []
    for wd in sorted(by_day):
        for (start, end), n in by_day[wd].most_common():
            if n < 2 or start is None:
                continue
            schedule.append(
                {
                    "day": wd,
                    "start": f"{start[0]:02d}:{start[1]:02d}",
                    "end": f"{end[0]:02d}:{end[1]:02d}" if end else None,
                    "note": None,
                }
            )
    if not schedule:
        return None
    age = age_from_text(title)
    return Course(
        title=title,
        source="mok_zory",
        url=group[0].url,
        provider=PROVIDER,
        city="Żory",
        venue=None,
        categories=classify(title),
        age_min=age.min_m if age else None,
        age_max=age.max_m if age else None,
        age_label=age.label if age else None,
        schedule=schedule,
        note="Dni i godziny z kalendarza MOK Żory (kilka najbliższych tygodni). Miejsce, wiek i cenę sprawdź u organizatora.",
    )


_ROWS_CACHE: dict[str, list[Row]] = {}


def fetch_rows(now: datetime) -> list[Row]:
    """Czyta kolejne strony harmonogramu, aż do końca okna czasowego. Wynik jest wspólny dla wydarzeń i zajęć."""
    key = now.date().isoformat()
    if key in _ROWS_CACHE:
        return _ROWS_CACHE[key]
    today = now.date()
    limit = today + timedelta(days=HORIZON_DAYS)
    rows: list[Row] = []
    for n in range(1, MAX_PAGES + 1):
        try:
            page = parse_rows(http.get_text(LIST_URL if n == 1 else PAGE_URL.format(n=n)), today)
        except Exception:
            if n == 1:
                raise
            break  # dalsze strony są dodatkiem, więc błąd na którejś kończy czytanie
        if not page:
            break
        rows += page
        if max(r.day for r in page) > limit:
            break
    rows = [r for r in rows if today <= r.day <= limit]
    _ROWS_CACHE[key] = rows
    return rows


class MokZory(Source):
    key = "mok_zory"
    label = "Miejski Ośrodek Kultury w Żorach"
    url = LIST_URL
    city = "Żory"
    priority = 50

    def fetch(self, now: datetime) -> list[Event]:
        events, _ = split_rows(fetch_rows(now))
        return [build_event(r) for r in events]


class MokZoryCourses(CourseSource):
    key = "mok_zory"
    label = "Zajęcia w MOK Żory"
    url = LIST_URL
    city = "Żory"
    priority = 40

    def fetch_courses(self, now: datetime) -> list[Course]:
        _, classes = split_rows(fetch_rows(now))
        courses = [build_course(g) for g in classes.values()]
        return [c for c in courses if c]
