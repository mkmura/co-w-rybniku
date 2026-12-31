"""Wiek uczestników zajęć: z tekstu („od 6 miesięcy do 6 lat”, „2-3-4-latki”) do przedziału w miesiącach.

Wiek trzymamy w miesiącach, bo rodzice maluchów liczą miesiącami, a starszych dzieci latami.
Granice są włącznie. Dwa tryby:
- strict: dla pól strukturalnych (Strefa Zajęć): „do 6 lat” to dokładnie 6 lat, a „do 12 lat i 11 miesięcy” to 12 lat 11 mies.;
- lenient: dla tekstu z opisów: „3-6 lat” znaczy dzieci w wieku 3, 4, 5 i 6 lat, czyli do 6 lat i 11 miesięcy.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

ADULT_FROM = 18 * 12  # miesięcy
NO_LIMIT_FROM = 90 * 12  # „do 99 lat” i podobne znaczą brak górnej granicy

_UNIT = r"(?:lat\w*|letni\w*|latk\w*|rok\w*|miesi\w*|mies\b\.?|m-c\w*|m-cy)"
_MONTHS_WORD = r"(?:miesi\w*|mies\b\.?|m-c\w*|m-cy)"
# liczba z jednostką, opcjonalnie z dopiskiem „i 5 miesięcy” („3 lata i 5 miesięcy”): grupa 3 to te dodatkowe miesiące
_TOKEN = re.compile(
    rf"(?<![\d:.,])(\d{{1,3}})(?:-(?:tu|ciu|miu|ch))?(?!\d)(?![:.,]\d)(?:\s*-?\s*({_UNIT})(?:\s+(?:i\s+)?(\d{{1,2}})\s*{_MONTHS_WORD})?)?",
    re.I,
)
_PRICE_OR_TIME = re.compile(r"\d{1,2}[:.]\d{2}|\d+(?:[ \u00a0]\d{3})*\s*(?:zł|pln)", re.I)
_SEP_RANGE = re.compile(r"^\s*(?:-|/|–|—)\s*$")
_SEP_DO = re.compile(r"^\s*do\s*$", re.I)
_EXTRA_MONTHS = re.compile(r"^\s+i\s+(\d{1,2})\s*mies\w*", re.I)
ROUND_FROM_YEARS = 3  # od tylu lat zaokrąglamy „3 lata i 5 miesięcy” do całych lat; maluchy zostają w miesiącach
_ADULTS = re.compile(r"doro[sś][łl]\w*|senior\w*|(?:dla\s+)?mam\s+i\s+kobiet\w*|\bkobiet\w*\s+i\s+mam\w*", re.I)


@dataclass(frozen=True)
class Age:
    min_m: int | None
    max_m: int | None
    label: str

    @property
    def adults_only(self) -> bool:
        return self.min_m is not None and self.min_m >= ADULT_FROM


def _unit_kind(unit: str | None) -> str | None:
    if not unit:
        return None
    u = unit.lower()
    return "m" if u.startswith("mies") or u.startswith("m-c") else "y"


def _to_months(value: int, kind: str) -> int:
    return value * 12 if kind == "y" else value


def _year_word(n: int, genitive: bool = False) -> str:
    if n == 1:
        return "roku" if genitive else "rok"
    if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14):
        return "lat" if genitive else "lata"
    return "lat"


def _fmt(value: int, kind: str) -> str:
    return f"{value} mies." if kind == "m" else str(value)


def _label(lo: tuple[int, str] | None, hi: tuple[int, str] | None) -> str:
    """Zwarta etykieta, np. „6 mies.–6 lat”, „3–6 lat”, „od 7 lat”."""
    if lo and hi:
        if lo[1] == hi[1] == "y":
            return f"{lo[0]}–{hi[0]} {_year_word(hi[0])}"
        if lo[1] == hi[1] == "m":
            return f"{lo[0]}–{hi[0]} mies."
        hi_text = f"{hi[0]} {_year_word(hi[0])}" if hi[1] == "y" else f"{hi[0]} mies."
        return f"{_fmt(*lo)}–{hi_text}"
    if lo:
        unit = ("mies." if lo[1] == "m" else _year_word(lo[0], genitive=True))
        return f"od {lo[0]} {unit}"
    if hi:
        unit = ("mies." if hi[1] == "m" else _year_word(hi[0], genitive=True))
        return f"do {hi[0]} {unit}"
    return ""


def parse_age(text: str | None, *, strict: bool = False) -> Age | None:
    """Pierwszy przedział wieku znaleziony w tekście albo None."""
    if not text:
        return None
    t = re.sub(r"[\u2013\u2014]", "-", text)
    t = _PRICE_OR_TIME.sub(" ", t)  # godziny i ceny to nie wiek

    tokens = list(_TOKEN.finditer(t))
    # grupujemy sąsiednie liczby połączone myślnikiem, „/” albo „do” w łańcuchy
    chains: list[list[re.Match]] = []
    for tok in tokens:
        if chains:
            gap = t[chains[-1][-1].end():tok.start()]
            if _SEP_RANGE.match(gap) or _SEP_DO.match(gap):
                chains[-1].append(tok)
                continue
        chains.append([tok])

    for chain in chains:
        units = [_unit_kind(m.group(2)) for m in chain]
        if not any(units):
            continue  # same liczby bez „lat” i „miesięcy” nie są wiekiem
        # liczba bez jednostki dziedziczy jednostkę z następnej
        kinds: list[str] = []
        nxt = next(u for u in units if u)
        for u in reversed(units):
            nxt = u or nxt
            kinds.append(nxt)
        kinds.reverse()
        values = [int(m.group(1)) for m in chain]
        before = t[:chain[0].start()].rstrip().lower()
        # „3 lata i 5 miesięcy” to dla rodzica „od 4 lat” (dolna granica w górę), a „do 5 lat i 7 miesięcy” to „do 5 lat”.
        # Maluchy (poniżej 3 lat) zostają w miesiącach, bo tam liczy się każdy miesiąc.
        full_year_hi: set[int] = set()
        for i, tok in enumerate(chain):
            extra_here = int(tok.group(3)) if tok.group(3) else 0
            if not extra_here or kinds[i] != "y":
                continue
            is_lower = i == 0 and not (before.endswith("do") and len(chain) == 1)
            if values[i] < ROUND_FROM_YEARS:
                values[i], kinds[i] = values[i] * 12 + extra_here, "m"
            elif is_lower:
                values[i] += 1
            else:
                full_year_hi.add(i)
        after = t[chain[-1].end():]
        is_od = before.endswith("od")
        is_do = before.endswith("do") and len(chain) == 1
        plus = bool(re.match(r"\s*\+", after))
        life = bool(re.match(r"\s*(?:miesi\w*\s+)?życia", after, re.I)) or bool(re.match(r"\s*życia", after, re.I))

        extra = _EXTRA_MONTHS.match(after)
        extra_m = int(extra.group(1)) if extra else 0
        lo = (values[0], kinds[0])
        hi = (values[-1], kinds[-1]) if len(chain) > 1 else None

        def upper(value: int, kind: str, full_year: bool = False) -> int:
            months = _to_months(value, kind)
            if full_year or (kind == "y" and not strict and not extra_m):
                return months + 11
            return months + extra_m

        last = len(chain) - 1
        if is_do:
            max_m = upper(*lo, full_year=0 in full_year_hi)
            return Age(None, None if max_m >= NO_LIMIT_FROM else max_m, _label(None, lo))
        if len(chain) == 1:
            if is_od or plus or life:
                min_m = _to_months(*lo)
                return Age(min_m, None, _label(lo, None))
            # pojedyncza liczba z jednostką: „dla 2 latków”, „6 lat”
            single = f"{lo[0]} {_year_word(lo[0])}" if lo[1] == "y" else f"{lo[0]} mies."
            return Age(_to_months(*lo), upper(*lo, full_year=0 in full_year_hi), single)
        if is_od and not strict and life:
            return Age(_to_months(*lo), None, _label(lo, None))
        min_m = _to_months(*lo)
        max_m = upper(*hi, full_year=last in full_year_hi)
        if max_m >= NO_LIMIT_FROM:
            return Age(min_m, None, _label(lo, None))
        return Age(min_m, max_m, _label(lo, hi))

    grades = parse_grades(text)
    if grades:
        return grades
    if _ADULTS.search(text):
        return Age(ADULT_FROM, None, "dorośli")
    return None


_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8}
_GRADE = re.compile(
    r"\bkl(?:as\w*|\.)\s*(?P<a>(?-i:[IVX]{1,4})|\d{1,2})(?:\s*[-–—]\s*(?P<b>(?-i:[IVX]{1,4})|\d{1,2}))?(?![\d\w])", re.I
)


def _grade_number(token: str) -> int | None:
    n = int(token) if token.isdigit() else _ROMAN.get(token.upper())
    return n if n and 1 <= n <= 8 else None


_SECONDARY = re.compile(r"ponadpodstaw|ponadgimnaz|licea|liceum|technik|szko\w+\s+średni\w*|\bLO\b|maturaln", re.I)


def parse_grades(text: str | None) -> Age | None:
    """Wiek z klasy („klasy 2–4”, „kl. I–III”): w podstawówce uczeń klasy N ma zwykle N+6 do N+7 lat,
    w szkole ponadpodstawowej (liceum, technikum) N+14 do N+15 lat."""
    text = text or ""
    for m in _GRADE.finditer(text):
        first = _grade_number(m.group("a"))
        last = _grade_number(m.group("b")) if m.group("b") else first
        if first is None or last is None or last < first:
            continue
        around = text[max(0, m.start() - 30):m.end() + 45]
        secondary = bool(_SECONDARY.search(around))
        base = 14 if secondary else 6
        lo, hi = first + base, last + base + 1
        label = f"kl. {first}–{last}" if last != first else f"kl. {first}"
        if secondary:
            label += " liceum"
        return Age(lo * 12, hi * 12 + 11, f"{label} ({lo}–{hi} lat)")
    return None


def matches(age_months: int, min_m: int | None, max_m: int | None) -> bool:
    return (min_m is None or min_m <= age_months) and (max_m is None or age_months <= max_m)


_NOT_AGE = re.compile(
    rf"(?:\bod\s+)?\d{{1,3}}(?:-(?:tu|ciu|miu|ch))?\s*-?\s*{_UNIT}\s+(?:doświadcz\w*|na\s+rynku|istnieje\w*|tradycji|działa\w*|pracy|temu)"
    rf"|(?:w\s+ciągu|przez|od)\s+\d{{1,3}}(?:-(?:tu|ciu|miu|ch))?\s*-?\s*{_UNIT}\s+(?:swojej\s+|naszej\s+|jej\s+|istnienia\s+|działalności\s+)?(?:działalno\w*|istnieni\w*|historii|obecności|pracy)"
    rf"|(?:działamy|istniejemy|jesteśmy)\s+(?:\w+\s+){{0,2}}od\s+\d{{1,3}}\s*{_UNIT}",
    re.I,
)
_NUM_WITH_UNIT = re.compile(rf"\d{{1,3}}(?:-(?:tu|ciu|miu|ch))?\s*-?\s*{_UNIT}", re.I)


def age_from_text(*texts: str | None) -> Age | None:
    """Wiek z opisu zajęć, gdy organizator nie podał go w osobnym polu („dla dzieci 4-6 lat”, „od 3 lat”).

    Bierzemy tylko przedziały zapisane liczbą z jednostką. Samo słowo „dorośli” albo „senior” w opisie
    (np. nazwa karty „Multisport Plus/Senior”) nie jest wiekiem uczestników, więc go pomijamy.
    """
    text = " ".join(t for t in texts if t)
    text = _NOT_AGE.sub(" ", text)  # „10 lat doświadczenia”, „działamy od 5 lat” to nie wiek uczestników
    grades = parse_grades(text)
    if grades:
        return grades
    if not _NUM_WITH_UNIT.search(re.sub(_PRICE_OR_TIME, " ", text)):
        return None
    age = parse_age(text, strict=False)
    if age is None or age.label == "dorośli" or (age.min_m is None and age.max_m is None):
        return None
    return age
