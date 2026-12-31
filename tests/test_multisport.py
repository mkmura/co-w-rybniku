"""Lista miejsc z kartą Multisport Kids (data/multisport.json) i zajęcia Szkoły Tańca Rondo."""
from __future__ import annotations

import copy
import json
from pathlib import Path

from scraper import multisport
from scraper.sources import manual_courses

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def real() -> dict:
    return json.loads((DATA / "multisport.json").read_text(encoding="utf-8"))


def test_real_file_is_valid():
    assert multisport.validate(real()) == []


def test_site_payload_has_places_in_kind_order():
    payload = multisport.places_for_site(DATA)
    assert payload and payload["kinds"] == multisport.KINDS
    kinds = [p["kind"] for p in payload["places"]]
    assert set(kinds) <= set(multisport.KINDS)
    assert payload["source"]["url"].startswith("https://www.kartamultisport.pl/")
    assert payload["checked"] == real()["checked"]


def test_missing_file_means_no_list(tmp_path):
    assert multisport.places_for_site(tmp_path) is None


def test_validation_catches_typos():
    data = copy.deepcopy(real())
    data["places"][0]["kind"] = "Basen"  # literówka w rodzaju
    data["places"][1]["id"] = data["places"][2]["id"]  # powtórzone id
    data["places"][3]["address"] = ""
    data["places"][4]["url"] = "ftp://x"
    data["checked"] = "19.12.2026"
    problems = " | ".join(multisport.validate(data))
    assert "kind" in problems and "unikalne" in problems and "address" in problems and "url" in problems and "checked" in problems


def test_load_raises_with_all_problems(tmp_path):
    bad = copy.deepcopy(real())
    bad["places"] = []
    (tmp_path / "multisport.json").write_text(json.dumps(bad), encoding="utf-8")
    try:
        multisport.places_for_site(tmp_path)
    except ValueError as exc:
        assert "brak listy places" in str(exc)
    else:
        raise AssertionError("pusta lista powinna być odrzucona")


def test_every_year_round_pool_says_swimming_courses_need_a_question():
    # Wyszukiwarka potwierdza wejście na pływalnię, a nie kursy nauki pływania, więc wpis nie może obiecywać więcej.
    pools = [p for p in real()["places"] if p["kind"] == "Baseny" and "letni" not in p["note"].lower() and "sezon" not in p["note"].lower()]
    assert pools and all("kursach nauki pływania" in p["note"] and "zapytać" in p["note"] for p in pools)


def test_rondo_courses_match_the_school_timetable():
    rows = json.loads((DATA / "courses.json").read_text(encoding="utf-8"))
    rondo = {c.title: c for c in manual_courses.parse_manual_courses(rows) if c.provider == "Szkoła Tańca Rondo"}
    assert set(rondo) == {"Przedszkolaki (taniec)", "Mix taneczny 7–12 lat", "Mix taneczny (grupa kontynuacji)"}
    assert all(c.multisport is True and c.categories == ["Taniec"] for c in rondo.values())
    pre, mix, cont = rondo["Przedszkolaki (taniec)"], rondo["Mix taneczny 7–12 lat"], rondo["Mix taneczny (grupa kontynuacji)"]
    assert [(s["day"], s["start"], s["end"]) for s in pre.schedule] == [(1, "16:30", "17:15")] and pre.price == "100 zł/miesiąc"
    assert [(s["day"], s["start"], s["end"]) for s in mix.schedule] == [(0, "17:30", "18:30")] and mix.price == "120 zł/miesiąc"
    assert [(s["day"], s["start"], s["end"]) for s in cont.schedule] == [(1, "17:15", "18:15")]
    assert (mix.age_min, mix.age_max) == (84, 155) and cont.age_min is None  # grafik nie podaje wieku grupy kontynuacji
