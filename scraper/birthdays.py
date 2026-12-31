"""Miejsca na urodziny dla dzieci: wczytanie i sprawdzenie data/birthdays.json, zapis do site/birthdays.json.

To dane wpisywane ręcznie (cenniki urodzin rzadko mają czytelny format), więc największym ryzykiem jest literówka
w cenie. Dlatego `validate` pilnuje spójności: każda liczba z cennika musi się pojawić w opisie ceny, wiek ma sensowne
granice, a adresy i kontakty mają właściwy kształt. Testy odpalają tę kontrolę na prawdziwym pliku.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path

KINDS = {"Sala zabaw", "Warsztaty", "Taniec i ruch", "Inne"}
UNITS = {"dziecko", "grupa"}
ID_RE = re.compile(r"^[a-z0-9_]+$")
PHONE_RE = re.compile(r"^\+?[\d ]{9,16}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _num(n: float) -> str:
    return str(int(n)) if float(n).is_integer() else str(n)


def _in_text(n: float, text: str) -> bool:
    """Czy liczba występuje w tekście jako osobna liczba (30 nie liczy się w „300”). Przecinek i kropka dziesiętna są równe."""
    flat = text.replace(",", ".")
    forms = {_num(n), f"{float(n):.2f}"}  # 9.5 i „9,50” to ta sama kwota
    return any(re.search(rf"(?<![\d.]){re.escape(f)}(?![\d]|\.\d)", flat) for f in forms)


def validate(data: dict) -> list[str]:
    """Zwraca listę problemów (pusta, gdy wszystko w porządku)."""
    problems: list[str] = []
    venues = data.get("venues")
    if not isinstance(venues, list) or not venues:
        return ["brak listy venues"]
    seen: set[str] = set()
    for i, v in enumerate(venues):
        vid = v.get("id") or f"#{i}"
        where = f"{vid}"

        def bad(msg: str) -> None:
            problems.append(f"{where}: {msg}")

        if not ID_RE.match(v.get("id") or ""):
            bad("id ma mieć małe litery, cyfry i _")
        if v.get("id") in seen:
            bad("powtórzone id")
        seen.add(v.get("id"))
        for key in ("name", "kind", "address", "city", "checked"):
            if not isinstance(v.get(key), str) or not v[key].strip():
                bad(f"brak pola {key}")
        if v.get("kind") not in KINDS:
            bad(f"nieznany rodzaj {v.get('kind')!r}")
        if isinstance(v.get("checked"), str) and not DATE_RE.match(v["checked"]):
            bad("checked ma mieć postać RRRR-MM-DD")

        lo, hi = v.get("age_min"), v.get("age_max")
        for label, val in (("age_min", lo), ("age_max", hi)):
            if val is not None and (not isinstance(val, int) or isinstance(val, bool) or not 0 <= val <= 216):
                bad(f"{label} to miesiące (0–216)")
        if isinstance(lo, int) and isinstance(hi, int) and lo > hi:
            bad("age_min jest większe niż age_max")
        if (lo is not None or hi is not None) and not v.get("age_label"):
            bad("jest wiek, ale brak age_label")
        kmin, kmax = v.get("min_kids"), v.get("max_kids")
        if isinstance(kmin, int) and isinstance(kmax, int) and kmin > kmax:
            bad("min_kids jest większe niż max_kids")

        for key in ("url", "contact_url"):
            if v.get(key) is not None and not str(v[key]).startswith("https://"):
                bad(f"{key} ma zaczynać się od https://")
        if v.get("phone") is not None and not PHONE_RE.match(v["phone"]):
            bad("telefon ma mieć postać +48 123 456 789")
        if v.get("email") is not None and not EMAIL_RE.match(v["email"]):
            bad("zły adres e-mail")
        if not v.get("sources"):
            bad("brak sources (skąd to wiemy)")
        for s in v.get("sources") or []:
            if not s.get("label") or not str(s.get("url", "")).startswith("https://"):
                bad(f"zły wpis w sources: {s}")
        if not v.get("packages") and not v.get("note"):
            bad("miejsce bez cennika musi mieć note z wyjaśnieniem")

        for p in v.get("packages") or []:
            name = p.get("name") or "?"
            if not p.get("name"):
                bad("pakiet bez nazwy")
            if p.get("unit") not in UNITS:
                bad(f"pakiet {name}: unit to dziecko albo grupa")
            if not isinstance(p.get("price"), (int, float)) or p["price"] <= 0:
                bad(f"pakiet {name}: brak ceny")
                continue
            text = p.get("price_text") or ""
            if not text:
                bad(f"pakiet {name}: brak price_text")
            numbers = [p["price"], p.get("price_alt"), p.get("extra"), p.get("extra_alt")]
            for n in numbers:
                if n is not None and not _in_text(n, text):
                    bad(f"pakiet {name}: liczby {_num(n)} nie ma w price_text ({text!r})")
            if p.get("price_alt") is not None and not (p.get("base_label") and p.get("alt_label")):
                bad(f"pakiet {name}: price_alt wymaga base_label i alt_label")
            if p.get("unit") == "grupa":
                if not isinstance(p.get("covers"), int) or p["covers"] < 1:
                    bad(f"pakiet {name}: grupa wymaga covers (ile osób w cenie)")
                if p.get("extra") is None:
                    bad(f"pakiet {name}: grupa wymaga extra (dopłata za kolejną osobę)")
                if p.get("price_alt") is not None and p.get("extra_alt") is None:
                    bad(f"pakiet {name}: price_alt wymaga extra_alt")
            pmax = p.get("max_kids")
            if isinstance(pmax, int) and isinstance(p.get("covers"), int) and pmax < p["covers"] - 1:
                bad(f"pakiet {name}: max_kids mniejsze niż covers")
    return problems


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise ValueError("data/birthdays.json: " + "; ".join(problems))
    return data


def build(data: dict, now: datetime) -> dict:
    """Wynik dla strony: bez komentarza dla autora pliku, z czasem generowania."""
    return {"generated_at": now.isoformat(timespec="seconds"), "updated": data.get("updated"), "venues": data["venues"]}


def write(data_dir: Path, site_dir: Path, now: datetime) -> int:
    """Zapisuje site/birthdays.json. Zwraca liczbę miejsc (0, gdy pliku z danymi nie ma)."""
    src = data_dir / "birthdays.json"
    if not src.exists():
        return 0
    payload = build(load(src), now)
    (site_dir / "birthdays.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return len(payload["venues"])
