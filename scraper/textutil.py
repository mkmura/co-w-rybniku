"""Pomocnicze funkcje do czyszczenia tekstu i rozpoznawania cech wydarzeń."""
from __future__ import annotations

import html
import re
import unicodedata

_PL_MAP = str.maketrans({"ł": "l", "Ł": "L"})


def clean(text: str | None) -> str:
    """Zamienia HTML-owe encje i białe znaki na zwykłą, jednoliniową spację."""
    if not text:
        return ""
    # \ufffd to znak zastępczy po źle odczytanym znaku (np. emoji ucięte na stronie): pokazywałby się jako ciemny romb z pytajnikiem
    text = html.unescape(text).replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "").replace("\ufffd", "")
    return re.sub(r"\s+", " ", text).strip()


def norm(text: str | None) -> str:
    """Tekst do porównań: małe litery, bez polskich znaków i interpunkcji."""
    text = clean(text).translate(_PL_MAP)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"[^a-z0-9]+", " ", text.lower())
    return text.strip()


def sentence_case(text: str) -> str:
    """„KONCERT NOWOROCZNY 2027” -> „Koncert noworoczny 2027” (tylko gdy cały tytuł wielkimi literami)."""
    text = clean(text)
    if len(text) > 3 and text.isupper():
        text = text.lower()
    return text[:1].upper() + text[1:]


# --- Wstęp wolny / płatny ----------------------------------------------------

_FREE = re.compile(
    r"wst[eę]p\s*(?::\s*)?(wolny|bezp[łl]atny)|wej[sś]cie\s+(wolne|bezp[łl]atne)|bezp[łl]atn|za\s+darmo|darmow|"
    r"wolny\s+wst[eę]p|wst[eę]p\s+na\s+zasadzie\s+wolnych\s+datk",
    re.I,
)
_PRICE = re.compile(r"\b\d{1,4}(?:[.,]\d{1,2})?\s*(?:z[łl]|pln)\b|\bbilet(?:y|ów|ow)?\b|kup\s+bilet|cena\s+biletu", re.I)


def detect_free(text: str | None) -> bool | None:
    """True = wstęp wolny, False = płatne, None = nie wiadomo (albo różnie)."""
    t = clean(text)
    if not t:
        return None
    free, paid = bool(_FREE.search(t)), bool(_PRICE.search(t))
    if free and not paid:
        return True
    if paid and not free:
        return False
    return None


# --- Kategorie ---------------------------------------------------------------

CATEGORIES = [
    "Dla dzieci",
    "Koncerty",
    "Teatr i kabaret",
    "Wystawy",
    "Warsztaty",
    "Kino",
    "Spotkania i literatura",
    "Sport",
    "Jarmarki i festyny",
]

_CATEGORY_RULES: list[tuple[str, re.Pattern[str]]] = [
    ("Dla dzieci", re.compile(r"\bdzieci|najmlodsz|zefirek|bajk|polkolonie|\bferie|mikolaj|szopk|maluch|krasnolud|teatr lalek|poranek|rodzinn|mlodziez|\btu czytamy|\btu kino")),
    ("Koncerty", re.compile(r"koncert|recital|orkiestr|\bchor(?:y|u|em|ze)?\b|filharmon|\bjazz|\brock|\bgala\b|koled|przy swiecach|tribute|symfoni|festiwal piosenki|muzyka|\bband\b|akustyczn")),
    ("Teatr i kabaret", re.compile(r"spektakl|teatr|kabaret|stand ?up|komedi|monodram|przedstawieni|scena doroslego|jaselk")),
    ("Wystawy", re.compile(r"wystaw|galeri|wernisaz|vernissage|ekspozycj")),
    ("Warsztaty", re.compile(r"warsztat|zajecia|lekcj|szkolen|kurs\b")),
    ("Kino", re.compile(r"\bkino|\bfilm|seans|pokaz filmow")),
    ("Spotkania i literatura", re.compile(r"spotkani|autorsk|ksiazk|klub ksiazki|wyklad|prelekcj|debat|dyskusj|czytam|literatur|opowiesc")),
    ("Sport", re.compile(r"\bbieg|turniej|\bmecz|rajd|maraton|zawody|mistrzostw|nordic|basen|pilka|zuzel|\brow\b")),
    ("Jarmarki i festyny", re.compile(r"jarmark|festyn|kiermasz|miasteczko|piknik|dni rybnika|piernik|\btargi|odpust")),
]


def classify(*texts: str | None) -> list[str]:
    """Zwraca listę kategorii na podstawie słów kluczowych (może być kilka)."""
    blob = norm(" ".join(t for t in texts if t))
    found = [name for name, rx in _CATEGORY_RULES if rx.search(blob)]
    return found or ["Inne"]


# --- Dzielnice ---------------------------------------------------------------

_DISTRICTS: list[tuple[str, re.Pattern[str]]] = [
    ("Chwałowice", re.compile(r"chwalowic|1 maja 91")),
    ("Boguszowice", re.compile(r"boguszowic")),
    ("Niedobczyce", re.compile(r"niedobczyc")),
    ("Ligota", re.compile(r"ligot|harcowk")),
    ("Maroko-Nowiny", re.compile(r"maroko|nowiny")),
    ("Meksyk", re.compile(r"meksyk")),
    ("Paruszowiec", re.compile(r"paruszowi")),
    ("Orzepowice", re.compile(r"orzepowic")),
    ("Kamień", re.compile(r"kamien")),
    ("Popielów", re.compile(r"popielow")),
    ("Zamysłów", re.compile(r"zamyslow")),
    ("Radziejów", re.compile(r"radziejow")),
    ("Gotartowice", re.compile(r"gotartowic")),
    ("Rybnicka Kuźnia", re.compile(r"rybnicka kuznia")),
    ("Grabownia", re.compile(r"grabowni")),
    ("Golejów", re.compile(r"golejow")),
    ("Stodoły", re.compile(r"stodol")),
    ("Niewiadom", re.compile(r"niewiadom|kopalni\w* ignacy|moscickiego 3")),
    ("Śródmieście", re.compile(r"teatr ziemi rybnickiej|plac teatralny|rynek|deptak|powstancow slaskich|sobieskiego|smolna|focus park|chrobrego|halo rybnik|sw\. antoniego|antoniczk")),
]


def detect_district(*texts: str | None) -> str | None:
    blob = norm(" ".join(t for t in texts if t))
    for name, rx in _DISTRICTS:
        if rx.search(blob):
            return name
    return None


DISTRICT_NAMES = [name for name, _ in _DISTRICTS]
