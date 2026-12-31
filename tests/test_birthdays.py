"""Urodzinki: kontrola spójności ręcznie wpisanych cenników i zapis do site/birthdays.json."""
from __future__ import annotations

import copy
import json
from datetime import datetime
from pathlib import Path

import pytest

from scraper import birthdays, run
from scraper.model import TZ

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "birthdays.json").read_text(encoding="utf-8"))
NOW = datetime(2026, 12, 19, 12, 0, tzinfo=TZ)


def venue(vid: str) -> dict:
    return next(v for v in DATA["venues"] if v["id"] == vid)


def test_real_file_is_valid():
    assert birthdays.validate(DATA) == []


def test_real_file_has_priced_venues_and_leads():
    priced = [v for v in DATA["venues"] if v["packages"]]
    leads = [v for v in DATA["venues"] if not v["packages"]]
    assert {v["id"] for v in priced} >= {"bombon", "dzungla", "bricks4kidz", "magma"}
    assert leads, "tropy bez cennika też mają być na liście"
    assert all(v["note"] for v in leads)


def test_bombon_prices_match_the_offer_page():
    pk = {p["name"]: p for p in venue("bombon")["packages"]}
    assert [(p["price"], p["price_alt"], p["extra"], p["extra_alt"]) for p in pk.values()] == [
        (300, 350, 30, 35), (350, 400, 35, 40), (450, 500, 45, 50), (550, 650, 50, 55)]
    assert all(p["covers"] == 10 for p in pk.values())
    assert pk["BOMBON (sala urodzinowa)"]["max_kids"] == 12
    assert venue("bombon")["age_min"] == 84 and venue("bombon")["age_soft"] is True


def test_magma_packages_match_the_posters():
    v = venue("magma")
    assert [(p["name"], p["price"], p["covers"], p["extra"]) for p in v["packages"]] == [
        ("Sportowy", 700, 10, 50), ("Sportowo-kreatywny", 900, 10, 50), ("Tematyczny full", 1100, 10, 50)]
    assert all(p["unit"] == "grupa" and p["duration"] == "2 godziny" for p in v["packages"])
    assert v["age_min"] == 60 and v["age_soft"] is True and v["age_label"] == "od 5 roku życia"
    assert v["phone"] == "+48 45 126 11 63" and v["email"] == "magmafitnesskids@gmail.com"
    assert len(v["extras"]) == 10 and all("zł" in x for x in v["extras"])


def test_dzungla_is_priced_per_child_with_minimum():
    v = venue("dzungla")
    assert [(p["unit"], p["price"]) for p in v["packages"]] == [("dziecko", 48), ("dziecko", 59)]
    assert v["min_kids"] == 6


def test_bricks_vip_counts_birthday_child_extra():
    pk = {p["name"]: p for p in venue("bricks4kidz")["packages"]}
    assert (pk["EXPERT"]["price"], pk["EXPERT"]["covers"]) == (750, 10)
    assert (pk["VIP"]["price"], pk["VIP"]["covers"]) == (999, 11)


def test_every_venue_has_checked_date_and_sources():
    for v in DATA["venues"]:
        assert v["checked"] <= "2027-12-31" and v["sources"], v["id"]


# --- kontrola błędów ----------------------------------------------------------------------------

def broken(mutate) -> list[str]:
    data = copy.deepcopy(DATA)
    mutate(data)
    return birthdays.validate(data)


def test_price_missing_in_text_is_caught():
    def typo(d):
        next(v for v in d["venues"] if v["id"] == "dzungla")["packages"][0]["price"] = 84
    assert any("84" in p for p in broken(typo))


def test_30_is_not_found_inside_300():
    # „300 zł” nie może uchodzić za potwierdzenie ceny 30 zł
    assert birthdays._in_text(300, "300 zł za grupę") and not birthdays._in_text(30, "300 zł za grupę")
    assert birthdays._in_text(9.5, "po 9,50 zł") and not birthdays._in_text(9.5, "po 19,50 zł")
    assert birthdays._in_text(95, "koordynator 95 zł")


@pytest.mark.parametrize("field, value, expected", [
    ("kind", "Cyrk", "nieznany rodzaj"),
    ("checked", "19.12.2026", "RRRR-MM-DD"),
    ("url", "http://bombon.info", "https://"),
    ("phone", "731-071-180", "telefon"),
    ("email", "bombon.info", "e-mail"),
    ("age_min", 300, "miesiące"),
    ("sources", [], "sources"),
])
def test_bad_fields_are_reported(field, value, expected):
    def mutate(d):
        next(v for v in d["venues"] if v["id"] == "bombon")[field] = value
    assert any(expected in p for p in broken(mutate)), field


def test_group_package_needs_covers_and_extra():
    def mutate(d):
        p = next(v for v in d["venues"] if v["id"] == "bricks4kidz")["packages"][0]
        del p["covers"]
        p["extra"] = None
    problems = broken(mutate)
    assert any("covers" in p for p in problems) and any("extra" in p for p in problems)


def test_alt_price_needs_labels():
    def mutate(d):
        del next(v for v in d["venues"] if v["id"] == "bombon")["packages"][0]["alt_label"]
    assert any("alt_label" in p for p in broken(mutate))


def test_lead_without_note_is_rejected():
    def mutate(d):
        next(v for v in d["venues"] if v["id"] == "pirat")["note"] = ""
    assert any("note" in p for p in broken(mutate))


def test_duplicate_ids_are_rejected():
    def mutate(d):
        d["venues"][1]["id"] = d["venues"][0]["id"]
    assert any("powtórzone" in p for p in broken(mutate))


# --- zapis --------------------------------------------------------------------------------------

def test_write_creates_site_file(tmp_path):
    data_dir, site = tmp_path / "data", tmp_path / "site"
    data_dir.mkdir(), site.mkdir()
    (data_dir / "birthdays.json").write_text(json.dumps(DATA, ensure_ascii=False), encoding="utf-8")
    assert birthdays.write(data_dir, site, NOW) == len(DATA["venues"])
    out = json.loads((site / "birthdays.json").read_text(encoding="utf-8"))
    assert out["generated_at"].startswith("2026-12-19") and "comment" not in out
    assert [v["id"] for v in out["venues"]] == [v["id"] for v in DATA["venues"]]


def test_write_without_data_file_does_nothing(tmp_path):
    assert birthdays.write(tmp_path, tmp_path, NOW) == 0
    assert not (tmp_path / "birthdays.json").exists()


def test_broken_file_does_not_stop_the_site(tmp_path, capsys):
    data_dir, site = tmp_path / "data", tmp_path / "site"
    data_dir.mkdir(), site.mkdir()
    bad = copy.deepcopy(DATA)
    bad["venues"][0]["kind"] = "Cyrk"
    (data_dir / "birthdays.json").write_text(json.dumps(bad, ensure_ascii=False), encoding="utf-8")
    run.run_birthdays(data_dir, site, NOW)  # nie wolno rzucić wyjątku
    assert "urodziny" in capsys.readouterr().out and not (site / "birthdays.json").exists()


def test_every_priced_venue_is_in_the_registry_and_watched():
    registry = json.loads((ROOT / "data" / "sources_registry.json").read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in registry["sources"] if e["section"] == "urodziny"}
    for vid, key in {"bombon": "bombon", "dzungla": "dzungla", "bricks4kidz": "bricks4kidz_urodziny", "magma": "magma_urodziny"}.items():
        assert key in entries and entries[key]["watch"], vid
        watched = {w["url"] for w in entries[key]["watch"]}
        assert venue(vid)["url"] in watched, f"{vid}: strona z ofertą nie jest obserwowana"
