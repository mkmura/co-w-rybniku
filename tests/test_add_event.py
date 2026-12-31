import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import add_from_issue as add  # noqa: E402

from scraper.sources import manual  # noqa: E402

BODY = """### Tytuł

Wieczór planszówek w Bazalab

### Data i godzina

15.01.2027 godz. 18:30

### Koniec (opcjonalnie)

_No response_

### Miejsce

Bazalab

### Adres

_No response_

### Miasto

_No response_

### Za darmo?

tak, wstęp wolny

### Kategorie

Spotkania i literatura, Dla dzieci, Wymyślona

### Link do wydarzenia

https://www.facebook.com/events/123456789/

### Opis

Przynieś grę
albo zagraj z nami.
"""


def test_row_from_issue():
    row = add.row_from_body(BODY)
    assert row == {
        "title": "Wieczór planszówek w Bazalab",
        "start": "2027-01-15T18:30",
        "url": "https://www.facebook.com/events/123456789/",
        "venue": "Bazalab",
        "free": True,
        "categories": ["Spotkania i literatura", "Dla dzieci"],  # nieznana kategoria odpada
        "description": "Przynieś grę albo zagraj z nami.",
    }
    ev = manual.parse_manual([row])[0]
    assert ev.start.isoformat() == "2027-01-15T18:30:00+01:00" and ev.free is True and ev.city == "Rybnik"


def test_date_only_and_bad_input():
    assert add.parse_when("2027-02-03", "x") == "2027-02-03"
    with pytest.raises(add.BadInput):
        add.parse_when("w sobotę", "Data i godzina")
    with pytest.raises(add.BadInput):
        add.row_from_body(BODY.replace("https://www.facebook.com/events/123456789/", "javascript:alert(1)"))
    with pytest.raises(add.BadInput):
        add.row_from_body(BODY.replace("Wieczór planszówek w Bazalab", ""))


def test_add_row_dedupes_and_sorts(tmp_path):
    path = tmp_path / "manual.json"
    path.write_text("[]", encoding="utf-8")
    late = add.row_from_body(BODY)
    early = dict(late, start="2027-01-02T10:00", url="https://example.com/a")
    assert add.add_row(late, path) is True
    assert add.add_row(early, path) is True
    assert add.add_row(late, path) is False  # ten sam link i termin
    rows = json.loads(path.read_text(encoding="utf-8"))
    assert [r["start"] for r in rows] == ["2027-01-02T10:00", "2027-01-15T18:30"]


def test_manual_ignores_non_http_links():
    row = {"title": "X", "start": "2027-01-02T10:00", "url": "javascript:alert(1)"}
    assert manual.parse_manual([row]) == []
