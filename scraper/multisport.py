"""Miejsca, które przyjmują karty Multisport dla dzieci: wczytanie i sprawdzenie data/multisport.json.

Lista pochodzi z oficjalnej wyszukiwarki Multisport (jej strona ładuje się skryptem, więc wpisujemy ją ręcznie).
Trafia do `site/courses.json` jako pole `multisport_places`, żeby zakładka „Zajęcia” nie potrzebowała kolejnego pliku.
Zły wpis nie psuje reszty strony: `run_courses` pomija listę i zostawia ostrzeżenie w logu.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

KINDS = ["Zajęcia", "Baseny", "Lodowisko, wrotki, trampoliny", "Kluby fitness", "Okolice"]  # kolejność na stronie
ID_RE = re.compile(r"^[a-z0-9_]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
URL_RE = re.compile(r"^https?://")


def validate(data: dict) -> list[str]:
    """Zwraca listę problemów (pusta, gdy wszystko w porządku)."""
    problems: list[str] = []
    if not DATE_RE.match(str(data.get("checked", ""))):
        problems.append("checked: oczekiwana data RRRR-MM-DD")
    src = data.get("source") or {}
    if not src.get("label") or not URL_RE.match(str(src.get("url", ""))):
        problems.append("source: wymagane label i url")
    places = data.get("places")
    if not isinstance(places, list) or not places:
        return problems + ["brak listy places"]
    seen: set[str] = set()
    for i, p in enumerate(places):
        where = f"places[{i}] ({p.get('id', '?')})"
        pid = str(p.get("id", ""))
        if not ID_RE.match(pid) or pid in seen:
            problems.append(f"{where}: id musi być unikalne i składać się z a-z, 0-9, _")
        seen.add(pid)
        for field in ("name", "address", "city", "cards"):
            if not str(p.get(field, "")).strip():
                problems.append(f"{where}: brak pola {field}")
        if p.get("kind") not in KINDS:
            problems.append(f"{where}: kind musi być jednym z {KINDS}")
        if p.get("url") and not URL_RE.match(p["url"]):
            problems.append(f"{where}: url musi zaczynać się od http")
    return problems


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise ValueError("data/multisport.json: " + "; ".join(problems))
    return data


def places_for_site(data_dir: Path) -> dict | None:
    """Treść pola `multisport_places` w courses.json albo None, gdy pliku nie ma."""
    path = data_dir / "multisport.json"
    if not path.exists():
        return None
    data = load(path)
    return {"checked": data["checked"], "source": data["source"], "note": data.get("note", ""), "kinds": KINDS, "places": data["places"]}
