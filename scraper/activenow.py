"""Harmonogram z systemu zapisów ActiveNow, tak jak widać go w tekście strony szkoły.

Szkoły (np. Lionki) osadzają ActiveNow skryptem, więc zwykłe pobranie strony nie widzi harmonogramu.
Tekst po wyrenderowaniu strony w przeglądarce (render_fetch.py) wygląda tak, wiersz po wierszu:

    16:10 – 17:00
    piątki
    DUŻY BASEN PIĄTEK 16:10
    13.11.2026 – 29.01.2027 (w trakcie)
    Pozostały 4 lekcje

Strona zapisów szkoły Duda Sport ma własny adres w ActiveNow i filtr „Miejsce”, którego wartości nie widać w kartach.
Dlatego render_fetch.py zapisuje tekst osobno dla każdego miejsca i oddziela go linią „=== MIEJSCE: Rybnik Yntka ===”.
Cena stoi w kartach pod datą kursu („900 zł za całość”).

Tu jest tylko parsowanie tego tekstu (funkcje czyste, testowane na zapisanej stronie)."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

DASH = r"[–—-]"
TIME_RE = re.compile(rf"^(\d{{1,2}}):(\d{{2}})\s*{DASH}\s*(\d{{1,2}}):(\d{{2}})$")
DAY_WORD = r"(?:poniedzia\w+|wtor\w+|[śs]rod\w+|czwart\w+|pi[ąa]t\w+|sobot\w+|niedziel\w+)"
DAY_RE = re.compile(rf"^{DAY_WORD}$", re.I)  # sam dzień: nagłówek sekcji („poniedziałek”)
DAYS_RE = re.compile(rf"^{DAY_WORD}(?:\s*,\s*{DAY_WORD})*$", re.I)  # dzień po godzinie: „piątki” albo „wtorki, piątki”
DATES_RE = re.compile(rf"(\d{{1,2}})\.(\d{{1,2}})(?:\.(\d{{4}}))?\s*{DASH}\s*(\d{{1,2}})\.(\d{{1,2}})\.(\d{{4}})")
LESSONS_RE = re.compile(r"(\d+)\s+lekcj", re.I)
HEADER_RE = re.compile(r"^#\s*pobrano:\s*(\S+)", re.M)
PLACE_RE = re.compile(r"^===\s*MIEJSCE:\s*(.+?)\s*===$")  # linia, którą dopisuje render_fetch przed tekstem danego miejsca
PRICE_RE = re.compile(r"\d[\d \u00a0]*\s*zł", re.I)
DAY_INDEX = {"pon": 0, "wto": 1, "śro": 2, "sro": 2, "czw": 3, "pią": 4, "pia": 4, "sob": 5, "nie": 6}
DAY_ABBR = ["pn", "wt", "śr", "cz", "pt", "sb", "nd"]
# Skąd wiadomo, który basen to który: z zdania „Basen Elektrownia – poniedziałki…” na stronie, a gdy go zabraknie, z tej tabeli.
DEFAULT_DAY_VENUE = {0: "elektrownia", 2: "elektrownia", 3: "elektrownia", 1: "boguszowice", 4: "boguszowice"}


@dataclass(frozen=True)
class Group:
    day: int
    start: str
    end: str
    label: str
    pool: str | None  # "mały" / "duży"
    kind: str  # ogolne | od3lat | maluchy | simby
    date_from: date | None
    date_to: date | None
    in_progress: bool
    lessons: int | None
    place: str | None = None  # „Rybnik Yntka”: tylko gdy strona ma filtr miejsca (Duda Sport)
    price: str | None = None  # „900 zł za całość”, gdy karta podaje cenę


def day_index(word: str) -> int | None:
    return DAY_INDEX.get(word.strip().lower()[:3])


def classify(label: str) -> str:
    """Rodzaj grupy z jej nazwy: „(SIMBY od 3 m.ż.…)”, „(9-24m.ż)”, „(od 3r.ż z rodzicem…)” albo zwykła grupa."""
    up = label.upper()
    if "DOROSL" in up or "DOROŚL" in up:
        return "dorosli"
    if "SIMBY" in up:
        return "simby"
    if re.search(r"\d+\s*[-–]\s*\d+\s*M\.?\s*Ż", up):
        return "maluchy"
    if re.search(r"OD\s*\d+\s*R\.?\s*Ż", up):
        return "od3lat"
    if "SEKCJ" in up:  # poziomy szkoły Misiek
        return "sekcja"
    if "DOSKONAL" in up:
        return "doskonalenie"
    if "PODSTAWOW" in up:
        return "podstawowa"
    return "ogolne"


def _pool(label: str) -> str | None:
    m = re.search(r"(MA[ŁL]Y|DU[ŻZ]Y)\s+BASEN", label.upper())
    return None if not m else ("mały" if m.group(1).startswith("MA") else "duży")


def _dates(line: str) -> tuple[date | None, date | None]:
    m = DATES_RE.search(line)
    if not m:
        return None, None
    d1, m1, y1, d2, m2, y2 = m.groups()
    try:
        end = date(int(y2), int(m2), int(d2))
        start_year = int(y1) if y1 else int(y2)
        start = date(start_year, int(m1), int(d1))
        if not y1 and start > end:
            start = date(start_year - 1, int(m1), int(d1))
    except ValueError:
        return None, None
    return start, end


def parse_groups(text: str) -> list[Group]:
    """Jedna grupa na jeden termin w tygodniu. Kurs 2x w tygodniu daje dwie grupy.

    Układ kart bywa różny: Lionki pokazują datę kursu i liczbę lekcji, szkoła Misiek tylko godziny i nazwę, Duda Sport
    dodaje jeszcze cenę. Karty stoją pod nagłówkami dni, więc kurs „wtorki, czwartki” pojawia się dwa razy. Pod nagłówkiem
    dnia bierzemy z karty tylko termin z tego dnia, dzięki czemu nic się nie dubluje. Linia „=== MIEJSCE: … ===” zaczyna
    tekst kolejnego miejsca (nagłówki dni zaczynają się wtedy od nowa)."""
    lines = [ln.strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if ln and not ln.startswith("# ")]
    groups: list[Group] = []
    section: int | None = None
    place: str | None = None
    i, n = 0, len(lines)
    while i < n:
        marker = PLACE_RE.match(lines[i])
        if marker:
            place, section = marker.group(1), None
            i += 1
            continue
        if not (TIME_RE.match(lines[i]) and i + 1 < n and DAYS_RE.match(lines[i + 1])):
            if DAY_RE.match(lines[i]):
                section = day_index(lines[i])  # nagłówek sekcji: od tej linii karty należą do tego dnia
            i += 1
            continue
        pairs = []
        while i + 1 < n and TIME_RE.match(lines[i]) and DAYS_RE.match(lines[i + 1]):
            t = TIME_RE.match(lines[i])
            pairs.append((f"{int(t.group(1)):02d}:{t.group(2)}", f"{int(t.group(3)):02d}:{t.group(4)}", lines[i + 1]))
            i += 2
        stop = lambda x: bool(TIME_RE.match(x) or DAY_RE.match(x) or PLACE_RE.match(x))  # noqa: E731
        label = lines[i] if i < n and not stop(lines[i]) else ""
        tail = []
        for x in lines[i + 1 : i + 7]:  # data kursu, liczba lekcji i cena; dalej zaczyna się następna karta albo reszta strony
            if stop(x):
                break
            tail.append(x)
        if not label:
            continue
        dates_line = next((x for x in tail if DATES_RE.search(x)), "")
        start, end = _dates(dates_line) if dates_line else (None, None)
        lessons = next((int(m.group(1)) for x in tail if not x.lower().startswith("pozosta") for m in [LESSONS_RE.search(x)] if m), None)
        price = ", ".join(_price_line(x) for x in tail if PRICE_RE.search(x)) or None
        for start_t, end_t, days_text in pairs:
            for word in re.findall(DAY_WORD, days_text, re.I):
                day = day_index(word)
                if day is None or (section is not None and day != section):
                    continue
                groups.append(Group(
                    day=day, start=start_t, end=end_t, label=label, pool=_pool(label), kind=classify(label),
                    date_from=start, date_to=end, in_progress="w trakcie" in dates_line.lower(), lessons=lessons,
                    place=place, price=price,
                ))
    return groups


def _price_line(line: str) -> str:
    """„grudzień 2026: 420 zł za miesiąc” -> „420 zł za miesiąc (grudzień 2026)”: kwota na początku, bo strona pokazuje tylko tekst do pierwszego przecinka."""
    line = re.sub(r"\s+", " ", line.replace("\u00a0", " ")).strip()
    m = re.match(r"^([^\W\d_]+ \d{4}):\s*(.+)$", line)
    return f"{m.group(2)} ({m.group(1)})" if m else line


def places_in(text: str) -> set[str]:
    """Miejsca, dla których tekst ma własną sekcję (puste, gdy strona nie ma filtra miejsca)."""
    return {m.group(1) for ln in text.splitlines() for m in [PLACE_RE.match(ln.strip())] if m}


def _amount(price: str) -> float:
    m = re.search(r"(\d[\d \u00a0]*)\s*zł", price)
    return float(re.sub(r"\D", "", m.group(1))) if m else 0.0


def summarize_price(groups: list[Group]) -> str | None:
    """Cena wpisu z cen jego grup: pierwsza (najniższa) kwota na początku, bo filtr „cena do” czyta pierwszą liczbę."""
    prices = list(dict.fromkeys(g.price for g in groups if g.price))
    if not prices:
        return None
    prices.sort(key=_amount)
    if len(prices) == 1:
        return prices[0]
    top = max(_amount(p) for p in prices)
    return f"{prices[0]} (w innych grupach do {int(top):,} zł)".replace(",", " ")


def parse_venues(text: str) -> dict[int, str]:
    """Dni tygodnia -> basen („elektrownia”, „boguszowice”), ze zdań w rodzaju „Basen Boguszowice – wtorki … i piątki …”."""
    out: dict[int, str] = {}
    for m in re.finditer(r"Basen\s+(\w+)\s*[–—-]\s*([^\n]*?)(?=Basen\s|\n|$)", text):
        venue = m.group(1).lower().replace("ń", "n")
        for word in re.findall(r"poniedzia\w+|wtor\w+|[śs]rod\w+|czwart\w+|pi[ąa]t\w+|sobot\w+|niedziel\w+", m.group(2), re.I):
            idx = day_index(word)
            if idx is not None:
                out[idx] = venue
    return {**DEFAULT_DAY_VENUE, **out}


def fetched_at(text: str) -> str | None:
    m = HEADER_RE.search(text)
    return m.group(1) if m else None


LEVEL_NOTE = {"podstawowa": "nauka podstawowa", "doskonalenie": "doskonalenie", "sekcja": "amatorska sekcja"}


def _note(g: Group, plain: bool = False) -> str:
    """Dopisek przy godzinie. `plain`: tylko basen i rodzic w wodzie, bez poziomu (tytuł wpisu już go podaje)."""
    low = g.label.lower()
    bits = [f"{g.pool} basen"] if g.pool else []
    if g.place:  # Duda Sport: „z rodzicem w wodzie” / „bez rodzica w wodzie” stoi w nazwie grupy
        if "bez rodzica" in low:
            bits.append("bez rodzica w wodzie")
        elif "z rodzicem" in low:
            bits.append("z rodzicem w wodzie")
    if plain:
        return ", ".join(bits)
    if g.kind in LEVEL_NOTE:  # „GR.1 - Podstawowa Nauka Pływania 2x w tygodniu (Pon 18.00 - Śr 19.00)”
        tag = re.search(r"gr\.?\s*(\d+)", low)
        times = re.search(r"(\d)x w (tygodniu|weekend)", low)
        bits = [x for x in (f"GR.{tag.group(1)}" if tag else "", LEVEL_NOTE[g.kind], f"{times.group(1)}x w {times.group(2)}" if times else "") if x]
    m = re.search(r"od\s*(\d+)\s*m\.?\s*ż", low)
    if g.kind == "simby" and m:
        bits.append(f"od {m.group(1)} mies.")
    if "kont" in low and g.kind != "ogolne":  # w zwykłych grupach „kont.” tylko dubluje godzinę, nie mówi nic nowego
        bits.append("kontynuacja")
    if g.kind == "od3lat":
        bits.append("z rodzicem w wodzie lub bez" if "lub bez" in low else "rodzic w wodzie")
    return ", ".join(bits)


def to_schedule(groups: list[Group], plain: bool = False) -> list[dict]:
    """Sloty tygodnia. Te same godziny z tym samym terminem kursu to równoległe grupy („2 grupy”)."""
    slots: dict[tuple, dict] = {}
    for g in sorted(groups, key=lambda g: (g.day, g.start, g.end, g.date_from or date.min)):
        key = (g.day, g.start, g.end, _note(g, plain))
        slot = slots.setdefault(key, {"day": g.day, "start": g.start, "end": g.end, "note": _note(g, plain), "_terms": []})
        slot["_terms"].append((g.date_from, g.date_to))
    out = []
    for slot in slots.values():
        terms = slot.pop("_terms")
        if len(terms) > 1 and len(set(terms)) == 1:
            slot["note"] = ", ".join(x for x in (slot["note"], f"{len(terms)} grupy") if x)
        out.append({**slot, "note": slot["note"] or None})
    return out


def _fmt(d1: date | None, d2: date | None) -> str:
    if not d1 or not d2:
        return ""
    first = d1.strftime("%d.%m") if d1.year == d2.year else d1.strftime("%d.%m.%Y")
    return f"{first}–{d2.strftime('%d.%m.%Y')}"


def describe_terms(groups: list[Group]) -> str:
    """„pn 14.12–08.03.2027 (w trakcie); pn 21.12.2026–15.03.2027” – kiedy startują i kończą się kursy."""
    seen: dict[tuple, str] = {}
    for g in sorted(groups, key=lambda g: (g.day, g.date_from or date.min)):
        key = (g.day, g.date_from, g.date_to)
        if key not in seen and g.date_from:
            seen[key] = f"{DAY_ABBR[g.day]} {_fmt(g.date_from, g.date_to)}" + (" (w trakcie)" if g.in_progress else "")
    return "; ".join(seen.values())
