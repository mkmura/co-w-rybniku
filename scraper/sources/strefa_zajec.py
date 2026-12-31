"""Strefa Zajęć (strefazajec.pl): system zapisów na zajęcia, z którego korzystają domy kultury.

Lista zajęć organizatora: /course?company_id=<id>. Karta zajęć ma tytuł, organizatora, miejscowość,
termin, instruktora i „Wiek uczestników” w stałym formacie („od 6 miesięcy do 6 lat”). Strona
pojedynczych zajęć ma dodatkowo opis, a w nim zwykle dni, godziny, sale i cenę.

Strona korzysta z publicznych adresów, które widzi każdy bez logowania. Pobieramy listę organizatorów
z Rybnika i okolic oraz po jednej stronie szczegółów na zajęcia (kilkadziesiąt zapytań na uruchomienie).
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

from bs4 import BeautifulSoup, Tag

from .. import http
from ..ages import Age, age_from_text, parse_age
from ..model import Course
from ..textutil import clean, detect_district, detect_free, norm
from .base import CourseSource

BASE = "https://www.strefazajec.pl"
COURSE_RE = re.compile(r"/course/view/id/(\d+)")
MAX_PAGES = 4


@dataclass(frozen=True)
class Company:
    name: str  # dokładnie jak w filtrze „Organizator” na Strefie Zajęć
    known_id: int | None = None  # id awaryjne, gdy nie uda się go odczytać z filtra
    venue: str | None = None
    address: str | None = None
    district: str | None = None
    city: str = "Rybnik"


COMPANIES = [
    Company("Dom Kultury w Rybniku - Boguszowicach", 788, "Dom Kultury Boguszowice", "Plac Pokoju 1", "Boguszowice"),
    Company("Dom Kultury w Rybniku - Chwałowicach", 613, "Dom Kultury Chwałowice", "ul. 1 Maja 91b", "Chwałowice"),
    Company("Dom Kultury Niedobczyce w Rybniku", None, "Dom Kultury Niedobczyce", None, "Niedobczyce"),
    Company("Dom Kultury w Rybniku - Niewiadomiu", None, "Dom Kultury Niewiadom", None, "Niewiadom"),
    Company("Industrialne Centrum Kultury w Rybniku - Niewiadomiu", None, "Industrialne Centrum Kultury", None, "Niewiadom"),
    Company("Teatr Ziemi Rybnickiej", 648, "Teatr Ziemi Rybnickiej"),
    Company("Miejski Ośrodek Kultury w Radlinie", None, "MOK Radlin", None, None, "Radlin"),
    Company("Miejski Ośrodek Kultury w Pszowie", None, "MOK Pszów", None, None, "Pszów"),
    Company("Rydułtowskie Centrum Kultury", None, "Rydułtowskie Centrum Kultury", None, None, "Rydułtowy"),
    Company("Wodzisławskie Centrum Kultury", None, "Wodzisławskie Centrum Kultury", None, None, "Wodzisław Śląski"),
    Company("Centrum Kultury i Biblioteka w Kornowacu", None, "Centrum Kultury i Biblioteka", None, None, "Kornowac"),
]

# kategorie ze Strefy Zajęć -> nasze
CATEGORY_MAP = {
    "muzyka": "Muzyka", "rytmika": "Muzyka", "śpiew": "Muzyka", "gra na instrumentach": "Muzyka",
    "sztuka": "Sztuka i rękodzieło", "rękodzieło": "Sztuka i rękodzieło", "malarstwo": "Sztuka i rękodzieło",
    "ceramika": "Sztuka i rękodzieło", "plastyka": "Sztuka i rękodzieło",
    "teatr": "Teatr",
    "taniec": "Taniec", "nowoczesny": "Taniec",
    "fitness": "Ruch i sport", "sport": "Ruch i sport", "joga": "Ruch i sport", "gimnastyka": "Ruch i sport",
    "zumba": "Ruch i sport", "sztuki walki": "Ruch i sport", "akrobatyka": "Ruch i sport",
    "edukacja": "Edukacja", "ogólnorozwojowe": "Edukacja", "języki": "Edukacja", "robotyka": "Edukacja",
}

DAY_STEMS = [  # (indeks dnia, 0 = poniedziałek; wzorzec)
    (0, r"poniedzia[łl]\w*|pon\b\.?"),
    (1, r"wtor\w*|wt\b\.?"),
    (2, r"[śs]rod\w*|[śs]r\b\.?"),
    (3, r"czwart\w*|czw\b\.?"),
    (4, r"pi[ąa]t\w*|pt\b\.?"),
    (5, r"sobot\w*|sob\b\.?"),
    (6, r"niedziel\w*|niedz\b\.?"),
]
DAY_RE = [(i, re.compile(rf"\b(?:{p})", re.I)) for i, p in DAY_STEMS]
TIME_RE = re.compile(r"(\d{1,2})[:.](\d{2})\s*(?:-|–|—|do)\s*(\d{1,2})[:.](\d{2})|(?:godz\.?|o)\s*(\d{1,2})[:.](\d{2})", re.I)
MONEY_RE = re.compile(r"\d[\d ]*(?:[,.]\d{1,2})?\s*zł", re.I)


# --- Lista zajęć -------------------------------------------------------------------------------

def _lines(node: Tag) -> list[str]:
    return [clean(x) for x in node.get_text("\n").split("\n") if clean(x)]


def _after(lines: list[str], label: str) -> str | None:
    """Wartość po etykiecie: w tej samej linii albo w następnej."""
    for i, line in enumerate(lines):
        if line.lower().startswith(label.lower()):
            rest = clean(line[len(label):])
            if rest:
                return rest
            return lines[i + 1] if i + 1 < len(lines) else None
    return None


def parse_term(text: str | None) -> tuple[str | None, str | None]:
    """„03.09.2026 - 25.06.2027” albo „01.09.2026” -> ISO."""
    if not text:
        return None, None
    found = re.findall(r"(\d{2})\.(\d{2})\.(\d{4})", text)
    iso = [f"{y}-{m}-{d}" for d, m, y in found]
    if not iso:
        return None, None
    return iso[0], iso[1] if len(iso) > 1 else None


def parse_listing(html: str) -> list[dict]:
    """Karty zajęć z jednej strony listy."""
    soup = BeautifulSoup(html, "html.parser")
    rows = []
    for h3 in soup.find_all("h3"):
        link = h3.find("a", href=COURSE_RE)
        if not link:
            continue
        cid = COURSE_RE.search(link["href"]).group(1)
        card: Tag = h3
        while card.parent is not None:  # najwyższy element, w którym jest tylko ta jedna karta
            titles = [x for x in card.parent.find_all("h3") if x.find("a", href=COURSE_RE)]
            if len(titles) > 1:
                break
            card = card.parent
        lines = _lines(card)
        org = card.find("a", href=re.compile(r"/company/"))
        kind_link = card.find("a", href=re.compile(r"course_type_id="))
        signup = card.find("a", href=re.compile(r"/course/go/"))
        cats = [clean(a.get_text()) for a in card.find_all("a", href=re.compile(r"category_id="))]
        note = next((l for l in lines if l.lower().startswith("zapisy ")), None)
        rows.append({
            "id": cid,
            "title": clean(link.get_text()),
            "url": f"{BASE}/course/view/id/{cid}",
            "signup_url": BASE + signup["href"] if signup else f"{BASE}/course/view/id/{cid}",
            "kind": clean(kind_link.get_text()).lower() if kind_link else "zajęcia",
            "categories": cats,
            "provider": clean(org.get_text()) if org else None,
            "city": _after(lines, "Lokalizacja:"),
            "term": _after(lines, "Termin:"),
            "instructor": _after(lines, "Instruktor:"),
            "age_text": _after(lines, "Wiek uczestników:"),
            "note": note,
        })
    return rows


def parse_pages(html: str) -> list[str]:
    """Adresy kolejnych stron listy (stronicowanie), bez powtórzeń."""
    soup = BeautifulSoup(html, "html.parser")
    out = []
    for a in soup.find_all("a", href=re.compile(r"[?&]page=\d+")):
        href = a["href"]
        url = href if href.startswith("http") else BASE + (href if href.startswith("/") else "/" + href)
        if url not in out:
            out.append(url)
    return out


def parse_company_ids(html: str, names: list[str]) -> dict[str, int]:
    """Filtr „Organizator” na stronie /course ma <option value="id">Nazwa</option>."""
    wanted = {norm(n): n for n in names}
    found: dict[str, int] = {}
    for opt in BeautifulSoup(html, "html.parser").find_all("option"):
        value = (opt.get("value") or "").strip()
        key = norm(opt.get_text())
        if value.isdigit() and key in wanted:
            found[wanted[key]] = int(value)
    return found


# --- Strona zajęć --------------------------------------------------------------------------------

def _description_blocks(soup: BeautifulSoup) -> list[Tag]:
    h2 = next((h for h in soup.find_all("h2") if clean(h.get_text()).lower() == "opis"), None)
    if not h2:
        return []
    blocks: list[Tag] = []
    for el in h2.find_all_next():
        if el.name == "h2":
            break
        if el.name in ("p", "li") and not el.find(["p", "li"]):
            blocks.append(el)
    return blocks


def parse_schedule(text: str) -> list[dict]:
    """Dni i godziny z jednego akapitu: „środy 16:30-17:00 Sala Lustrzana (parter)”."""
    t = clean(text)
    m = TIME_RE.search(t)
    if not m:
        return []
    head = t[: m.start()]
    days = sorted({i for i, rx in DAY_RE if rx.search(head)})
    if not days:
        return []
    if m.group(1):
        start, end = f"{int(m.group(1)):02d}:{m.group(2)}", f"{int(m.group(3)):02d}:{m.group(4)}"
    else:
        start, end = f"{int(m.group(5)):02d}:{m.group(6)}", None
    note = clean(t[m.end():]).strip(" ,;-–") or None
    return [{"day": d, "start": start, "end": end, "note": note[:80] if note else None} for d in days]


def parse_price(blocks: list[Tag]) -> str | None:
    for b in blocks:
        text = clean(b.get_text(" "))
        m = re.search(r"\bCena\b\s*:?\s*(.+)", text, re.I)
        if m and MONEY_RE.search(m.group(1)):
            rest = re.sub(r"(?<=\S)\s+(?=\d[\d ]*(?:[,.]\d{1,2})?\s*zł)", ", ", m.group(1))
            return rest[:90]
    return None


def _age_from_page(detail: dict) -> Age | None:
    """Wiek, gdy pola „wiek od/do” są puste: „Wiek uczestników: 30+” albo zdanie w opisie zajęć."""
    hint = clean(detail.get("age_hint"))
    plus = re.fullmatch(r"(\d{1,2})\s*\+", hint)
    if plus:
        return parse_age(f"od {plus.group(1)} lat")
    return age_from_text(detail.get("all_text"))


def parse_detail(html: str) -> dict:
    soup = BeautifulSoup(html, "html.parser")
    facts: dict[str, str] = {}
    for dt in soup.find_all("dt"):
        dd = dt.find_next_sibling("dd")
        if dd:
            facts[clean(dt.get_text()).lower()] = clean(dd.get_text(" "))

    blocks = _description_blocks(soup)
    groups: list[dict] = []
    current: dict | None = None
    loose: list[dict] = []
    intro: list[str] = []
    for b in blocks:
        text = clean(b.get_text(" "))
        if not text:
            continue
        for strong in b.find_all("strong"):
            label = clean(strong.get_text())
            age = parse_age(label)
            if age and len(label) <= 80 and not label.lower().startswith("cena"):
                name = clean(re.sub(r"\d.*$", "", label)).strip(" -–:,")
                current = {"name": name, "age": age, "schedule": []}
                groups.append(current)
        sched = parse_schedule(text)
        if sched:
            (current["schedule"] if current else loose).extend(sched)
        elif not re.match(r"(cena|prowadz|instruktor)", text, re.I) and len(intro) < 2 and not groups:
            intro.append(text)

    spots = facts.get("wolnych miejsc", "")
    # Wiek bywa tylko w dalszej części opisu („grupa dla dzieci od 8 do 11 lat”) albo w polu „Wiek uczestników: 30+”;
    # krótki opis na liście ucina to po 320 znakach, więc czytamy cały tekst opisu.
    all_text = clean(" ".join(clean(b.get_text(" ")) for b in blocks))
    age_from, age_to = facts.get("wiek od"), facts.get("wiek do")
    return {
        "groups": groups,
        "schedule": loose,
        "lessons": parse_lessons(html),
        "price": parse_price(blocks),
        "description": clean(" ".join(intro))[:320],
        "spots_left": int(spots) if spots.isdigit() else None,
        "age_text": f"od {age_from} do {age_to}" if age_from and age_to else None,
        "age_hint": facts.get("wiek uczestników") or (re.search(r"wiek uczestnik\w*\s*:?\s*(\d{1,2}\s*\+)", soup.get_text(" "), re.I) or [None, None])[1],
        "all_text": all_text,
    }


# --- Tabela „Lekcje” (kolejne zajęcia z datą, godziną, czasem trwania, grupą i miejscem) ------------------

LESSON_DATE = re.compile(r"(\d{2})\.(\d{2})\.(\d{4})")
LESSON_TIME = re.compile(r"(\d{1,2}):(\d{2})")
LESSON_HOURS = re.compile(r"(\d+)\s*godz", re.I)
LESSON_MINUTES = re.compile(r"(\d+)\s*min", re.I)
LESSON_WINDOW_DAYS = 84  # tyle dni do przodu oglądamy, żeby ustalić stały plan
KNOWN_PLACES = {"harc[óo]wk": "Klub Kultury Harcówka"}  # miejsca, które nie są salą w siedzibie organizatora


def parse_lessons(html: str) -> list[dict]:
    """Wiersze tabeli „Lekcje”: {date: ISO, start: „16:00”, minutes: 60|None, group, place}.
    Dzień tygodnia liczymy z daty, więc skrót dnia na stronie nie ma znaczenia."""
    soup = BeautifulSoup(html, "html.parser")
    out: list[dict] = []
    for table in soup.find_all("table"):
        head = " ".join(clean(th.get_text()) for th in table.find_all("th")).lower()
        if "czas trwania" not in head:
            continue
        for tr in table.find_all("tr"):
            cells = tr.find_all("td")
            if len(cells) < 2:
                continue
            when = clean(cells[0].get_text(" "))
            d, t = LESSON_DATE.search(when), LESSON_TIME.search(when)
            if not d or not t:
                continue
            try:
                day = date(int(d.group(3)), int(d.group(2)), int(d.group(1)))
            except ValueError:
                continue
            length = clean(cells[1].get_text(" "))
            hours, mins = LESSON_HOURS.search(length), LESSON_MINUTES.search(length)
            minutes = (int(hours.group(1)) * 60 if hours else 0) + (int(mins.group(1)) if mins else 0)
            group = clean(cells[2].get_text(" ")) if len(cells) > 2 else ""
            place = clean(cells[3].get_text(" ")) if len(cells) > 3 else ""
            out.append({
                "date": day.isoformat(),
                "start": f"{int(t.group(1)):02d}:{t.group(2)}",
                "minutes": minutes or None,
                "group": group,
                "place": re.sub(r"^[^,]{2,30},\s*", "", place) if "," in place else place,
            })
    return out


def _plus(start: str, minutes: int | None) -> str | None:
    if not minutes:
        return None
    total = int(start[:2]) * 60 + int(start[3:]) + minutes
    return f"{total // 60 % 24:02d}:{total % 60:02d}" if total < 24 * 60 else None


def slots_from_lessons(lessons: list[dict], today: date) -> list[dict]:
    """Stały tygodniowy plan z najbliższych lekcji: dzień, godzina, koniec, notatka z grupą i miejscem.
    Pojedyncze, odstające terminy (np. odrabianie) pomijamy, chyba że to jedyne, co jest."""
    horizon = date.fromordinal(today.toordinal() + LESSON_WINDOW_DAYS)
    counts: dict[tuple, int] = {}
    for lesson in lessons:
        day = date.fromisoformat(lesson["date"])
        if not (today <= day <= horizon):
            continue
        key = (day.weekday(), lesson["start"], _plus(lesson["start"], lesson["minutes"]), lesson["group"], lesson["place"])
        counts[key] = counts.get(key, 0) + 1
    keys = [k for k, n in counts.items() if n >= 2] or list(counts)
    slots = []
    for weekday, start, end, group, place in sorted(keys, key=lambda k: (k[0], k[1], k[3], k[4])):
        note = ", ".join(x for x in (group, place) if x)
        slots.append({"day": weekday, "start": start, "end": end, "note": note[:80] or None})
    return slots[:12]


def lesson_venue(lessons: list[dict], today: date) -> str | None:
    """Gdy wszystkie najbliższe lekcje są w miejscu spoza siedziby (np. Harcówka), zwraca jego nazwę."""
    places = {l["place"] for l in lessons if l["date"] >= today.isoformat() and l["place"]}
    if len(places) != 1:
        return None
    (place,) = places
    for pattern, name in KNOWN_PLACES.items():
        if re.search(pattern, place, re.I):
            return name
    return None



# --- Składanie zajęć -------------------------------------------------------------------------------

def _categories(raw: list[str]) -> list[str]:
    out: list[str] = []
    for c in raw:
        mapped = CATEGORY_MAP.get(c.lower())
        if mapped and mapped not in out:
            out.append(mapped)
    return out or ["Inne"]


def _is_free(price: str | None, text: str) -> bool | None:
    if price and re.search(r"\b0\s*zł\b", price):
        return True
    if price:
        return False
    return detect_free(text)


def build_courses(row: dict, detail: dict | None, company: Company, today: date) -> list[Course]:
    kind = row["kind"]
    if "online" in kind:
        return []
    title = row["title"]
    if re.search(r"p[óo][łl]kolon|kolonie|ferie", title, re.I):
        kind = "półkolonie"
    starts, ends = parse_term(row["term"])
    if ends and ends < today.isoformat():
        return []
    if not ends and starts and kind != "zajęcia" and starts < today.isoformat():
        return []  # jednorazowy warsztat lub turnus, który już był

    age = parse_age(row["age_text"] or (detail or {}).get("age_text"), strict=True)
    if age is None and detail:
        age = _age_from_page(detail)
    city = row["city"] or company.city
    base = dict(
        source="strefa_zajec",
        url=row["url"],
        signup_url=row["signup_url"],
        provider=row["provider"] or company.name,
        city=city,
        venue=company.venue if city == company.city else None,
        address=company.address if city == company.city else None,
        district=company.district if city == company.city else detect_district(title),
        categories=_categories(row["categories"]),
        starts=starts,
        ends=ends,
        kind=kind,
        instructor=row["instructor"],
        note=row["note"],
    )
    detail = detail or {}
    lessons = detail.get("lessons") or []
    stale_after = date.fromordinal(today.toordinal() - 120).isoformat()
    if lessons and not ends and starts and starts < stale_after and max(l["date"] for l in lessons) < today.isoformat():
        return []  # bez daty końca, sprzed kilku miesięcy i bez żadnej przyszłej lekcji: zeszły sezon
    if lessons and (place := lesson_venue(lessons, today)):
        base.update(venue=place, address=None)
    price = detail.get("price")
    common = dict(
        base,
        price=price,
        free=_is_free(price, f"{title} {detail.get('description', '')}"),
        description=detail.get("description", ""),
        spots_left=detail.get("spots_left"),
    )

    groups = detail.get("groups") or []
    if len(groups) >= 2:  # np. „Mini Nutki 6 mies.–2 lat” i „Półnutki 3–6 lat” w jednych zajęciach
        return [
            Course(
                title=f"{title}: {g['name']}" if g["name"] else title,
                age_min=g["age"].min_m, age_max=g["age"].max_m, age_label=g["age"].label,
                schedule=g["schedule"] or [],
                **common,
            )
            for g in groups
        ]
    schedule = (groups[0]["schedule"] if groups else []) + detail.get("schedule", [])
    if not schedule and lessons:
        schedule = slots_from_lessons(lessons, today)
    return [Course(
        title=title,
        age_min=age.min_m if age else None,
        age_max=age.max_m if age else None,
        age_label=age.label if age else None,
        schedule=schedule,
        **common,
    )]


class StrefaZajec(CourseSource):
    key = "strefa_zajec"
    label = "Strefa Zajęć (zapisy w domach kultury)"
    url = BASE + "/"
    priority = 70

    def fetch_courses(self, now: datetime) -> list[Course]:
        index = http.get_text(f"{BASE}/course")
        ids = parse_company_ids(index, [c.name for c in COMPANIES])
        out: list[Course] = []
        errors = 0
        companies = 0
        for company in COMPANIES:
            cid = ids.get(company.name) or company.known_id
            if not cid:
                continue
            companies += 1
            try:
                rows = self._listing(cid)
            except Exception as exc:  # noqa: BLE001
                print(f"::warning::[strefa_zajec] {company.name}: {type(exc).__name__}: {exc}")
                errors += 1
                continue
            for row in rows:
                detail = None
                try:
                    detail = parse_detail(http.get_text(row["url"]))
                except Exception:  # noqa: BLE001 – bez szczegółów zostają dane z listy
                    pass
                out += build_courses(row, detail, company, now.date())
        if companies and errors == companies:
            raise RuntimeError("żaden organizator nie odpowiedział")
        return out

    @staticmethod
    def _listing(company_id: int) -> list[dict]:
        url = f"{BASE}/course?company_id={company_id}"
        html = http.get_text(url)
        rows = parse_listing(html)
        for page_url in parse_pages(html)[: MAX_PAGES - 1]:
            rows += parse_listing(http.get_text(page_url))
        seen: set[str] = set()
        return [r for r in rows if not (r["id"] in seen or seen.add(r["id"]))]
