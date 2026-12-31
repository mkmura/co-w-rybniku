"""Zamienia treść zgłoszenia (formularz „Dodaj wydarzenie”) na wpis w data/manual.json.

Używane przez .github/workflows/add-event.yml. Treść zgłoszenia przychodzi w zmiennej
środowiskowej ISSUE_BODY (nigdy nie wklejamy jej do polecenia powłoki).
Przy błędzie: komunikat po polsku na stderr i kod wyjścia 1.
"""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scraper.textutil import CATEGORIES  # noqa: E402

MANUAL = ROOT / "data" / "manual.json"
EMPTY = {"", "_no response_", "none"}
FORMATS = ["%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%d.%m.%Y %H:%M", "%Y-%m-%d", "%d.%m.%Y"]


class BadInput(ValueError):
    pass


def sections(body: str) -> dict[str, str]:
    """Formularz GitHuba zapisuje pola jako „### Etykieta” + wartość."""
    out: dict[str, str] = {}
    for m in re.finditer(r"^###\s+(.+?)\s*\n+(.*?)(?=^###\s|\Z)", body.replace("\r\n", "\n"), re.S | re.M):
        value = m[2].strip()
        out[m[1].strip().lower()] = "" if value.lower() in EMPTY else value
    return out


def parse_when(text: str, field: str) -> str:
    cleaned = re.sub(r"\bgodz\.?", "", text, flags=re.I).replace(",", " ")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    for fmt in FORMATS:
        try:
            dt = datetime.strptime(cleaned, fmt)
        except ValueError:
            continue
        return dt.strftime("%Y-%m-%dT%H:%M") if "%H" in fmt else dt.strftime("%Y-%m-%d")
    raise BadInput(f"Nie rozumiem pola „{field}”. Wpisz np. 2027-01-15 20:00 albo 15.01.2027 20:00.")


def row_from_body(body: str) -> dict:
    s = sections(body)
    title = re.sub(r"[\x00-\x1f]", " ", s.get("tytuł", "")).strip()[:160]
    url = s.get("link do wydarzenia", "").strip()
    if not title:
        raise BadInput("Brakuje tytułu.")
    if not re.match(r"^https?://\S+$", url):
        raise BadInput("Link do wydarzenia musi zaczynać się od https:// i nie może mieć spacji.")
    start = parse_when(s.get("data i godzina", ""), "Data i godzina")

    row: dict = {"title": title, "start": start, "url": url}
    if s.get("koniec (opcjonalnie)"):
        row["end"] = parse_when(s["koniec (opcjonalnie)"], "Koniec")
    for key, field in (("venue", "miejsce"), ("address", "adres"), ("city", "miasto")):
        if s.get(field):
            row[key] = s[field][:120]
    darmo = s.get("za darmo?", "").lower()
    if darmo.startswith("tak"):
        row["free"] = True
    elif darmo.startswith("nie,"):
        row["free"] = False
    cats = [c.strip() for c in s.get("kategorie", "").split(",")]
    cats = [c for c in cats if c in CATEGORIES]
    if cats:
        row["categories"] = cats
    if s.get("opis"):
        row["description"] = re.sub(r"\s+", " ", s["opis"])[:400]
    return row


def add_row(row: dict, path: Path = MANUAL) -> bool:
    """Dopisuje wpis; zwraca False, gdy takie samo wydarzenie (link + start) już jest."""
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    if any(r.get("url") == row["url"] and r.get("start") == row["start"] for r in rows):
        return False
    rows.append(row)
    rows.sort(key=lambda r: r.get("start", ""))
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return True


def main() -> int:
    try:
        row = row_from_body(os.environ.get("ISSUE_BODY", ""))
    except BadInput as err:
        print(str(err), file=sys.stderr)
        return 1
    added = add_row(row)
    print(row["title"] + ("" if added else " (już było na liście)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
