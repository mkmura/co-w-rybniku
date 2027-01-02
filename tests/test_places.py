"""Miejsca na wycieczki: kontrola ręcznie dobranej listy (data/places.json) i zapis do site/places.json."""
from __future__ import annotations

import copy
import json
import re
from datetime import datetime
from pathlib import Path

from scraper import places, run
from scraper.model import TZ

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / "data" / "places.json").read_text(encoding="utf-8"))
NOW = datetime(2027, 1, 1, 12, 0, tzinfo=TZ)


def place(pid: str) -> dict:
    return next(p for p in DATA["places"] if p["id"] == pid)


def test_real_file_is_valid():
    assert places.validate(DATA) == []


def test_real_file_covers_the_kinds_the_user_asked_for():
    kinds = {p["kind"] for p in DATA["places"]}
    assert kinds == set(places.KINDS), "każdy rodzaj z listy ma mieć przynajmniej jedno miejsce"
    names = " ".join(p["name"] for p in DATA["places"]).lower()
    for wanted in ("park linowy", "planetarium", "zoo", "kąpielisko", "utopca"):
        assert wanted in names or any(wanted in p["name"].lower() or wanted in p["kind"].lower() for p in DATA["places"]), wanted


def test_known_points_are_where_they_should_be():
    # kontrola sensu, gdyby ktoś zamienił lat i lon albo przepisał współrzędne z literówką
    ignacy = place("ignacy")
    assert places.distance_km(ignacy["lat"], ignacy["lon"]) < 10      # Niewiadom w Rybniku
    assert 30 < places.distance_km(place("slaskie_zoo")["lat"], place("slaskie_zoo")["lon"]) < 45  # Chorzów
    utopiec = place("utopiec")
    assert utopiec["town"] == "Brenna" and 49.6 < utopiec["lat"] < 49.7   # szlak Utopca jest w Brennej, nie w Ustroniu

    # małe miejsca: zagroda w Kamieniu jest w Rybniku, gród stoi w Arboretum w Raciborzu (kilkadziesiąt metrów od siebie)
    zagroda = place("zagroda_3_siostry")
    assert places.distance_km(zagroda["lat"], zagroda["lon"]) < 10
    grod, arboretum = place("raciborski_grod"), place("arboretum")
    assert places.distance_km(grod["lat"], grod["lon"], (arboretum["lat"], arboretum["lon"])) < 0.5
    assert 25 < places.distance_km(place("warownia_pszczyna")["lat"], place("warownia_pszczyna")["lon"]) < 40  # Pszczyna


def test_arboretum_does_not_promise_a_closed_mini_zoo():
    # mini ZOO w raciborskim Arboretum jest zamknięte na przebudowę: opis ma to mówić, a godziny nie mogą go obiecywać
    a = place("arboretum")
    assert "zamknięte" in a["blurb"]
    assert "mini zoo" not in a.get("hours", "").lower()


def test_distance_is_a_straight_line_in_km():
    assert round(places.distance_km(50.2649, 19.0238)) in range(38, 44)   # Katowice
    assert places.distance_km(*places.RYBNIK) == 0


def test_every_place_has_a_source_and_a_check_date():
    for p in DATA["places"]:
        assert p["source"]["url"].startswith("https://"), p["id"]
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", p["checked"]), p["id"]


def test_prices_are_not_copied_into_the_list():
    # ceny się zmieniają, a lista nie ma jak ich pilnować: link do strony obiektu wystarcza
    assert not any(re.search(r"\d\s*zł", json.dumps(p, ensure_ascii=False)) for p in DATA["places"])


def broken(**changes) -> dict:
    data = copy.deepcopy(DATA)
    data["places"][0].update(changes)
    return data


def test_validate_catches_swapped_coordinates():
    p = DATA["places"][0]
    assert any("poza Śląskiem" in x for x in places.validate(broken(lat=p["lon"], lon=p["lat"])))


def test_validate_catches_a_point_too_far_from_rybnik():
    assert any("km od Rybnika" in x for x in places.validate(broken(lat=50.9, lon=19.6)))


def test_validate_catches_unknown_kind_duplicate_id_and_missing_source():
    assert any("nieznany rodzaj" in x for x in places.validate(broken(kind="Lotnisko")))
    data = copy.deepcopy(DATA)
    data["places"][1]["id"] = data["places"][0]["id"]
    assert any("powtórzone id" in x for x in places.validate(data))
    assert any("brak source" in x for x in places.validate(broken(source={})))
    assert any("indoor" in x for x in places.validate(broken(indoor="maybe")))


def test_validate_catches_age_without_label_and_same_coordinates():
    assert any("brak age_label" in x for x in places.validate(broken(age_min=36, age_label=None)))
    data = copy.deepcopy(DATA)
    data["places"][1].update(lat=data["places"][0]["lat"], lon=data["places"][0]["lon"])
    assert any("te same współrzędne" in x for x in places.validate(data))


def test_build_sorts_from_nearest_and_adds_km():
    payload = places.build(DATA, NOW)
    kms = [p["km"] for p in payload["places"]]
    assert kms == sorted(kms) and kms[0] <= 2
    assert payload["kinds"] == places.KINDS
    assert not any(k.startswith("_") for p in payload["places"] for k in p)


def test_write_and_run_keep_going_when_the_file_is_broken(tmp_path, capsys):
    (tmp_path / "data").mkdir()
    site = tmp_path / "site"
    site.mkdir()
    assert places.write(tmp_path / "data", site, NOW) == 0          # brak pliku: zakładki po prostu nie ma
    bad = copy.deepcopy(DATA)
    bad["places"][0]["lat"] = 10
    (tmp_path / "data" / "places.json").write_text(json.dumps(bad), encoding="utf-8")
    run.run_places(tmp_path / "data", site, NOW)                     # nie rzuca wyjątku
    assert "miejsca" in capsys.readouterr().out and not (site / "places.json").exists()
    (tmp_path / "data" / "places.json").write_text(json.dumps(DATA), encoding="utf-8")
    assert places.write(tmp_path / "data", site, NOW) == len(DATA["places"])
    assert json.loads((site / "places.json").read_text(encoding="utf-8"))["places"][0]["km"] <= 2


def test_page_ids_used_by_the_script_exist_in_the_html():
    js = (ROOT / "site" / "miejsca.js").read_text(encoding="utf-8")
    html = (ROOT / "site" / "index.html").read_text(encoding="utf-8")
    ids = set(re.findall(r'\$\("(mi-[a-z-]+)"\)', js)) | set(re.findall(r'"(mi-age-[ym])"', js))
    assert ids >= {"mi-map", "mi-list", "mi-count", "mi-km", "mi-kml", "mi-csv", "mi-sources"}
    for i in ids:
        assert f'id="{i}"' in html, i
    assert 'data-tab="places"' in html and '<script src="miejsca.js">' in html


def test_narrow_gauge_railway_and_rope_parks_are_in_the_right_place():
    # pinezka kolejki w Rudach była kiedyś ok. 5 km od stacji; Stacyjkowo jest zamknięte na stałe, więc go nie ma
    kolejka = place("kolejka_rudy")
    assert places.distance_km(kolejka["lat"], kolejka["lon"], (50.1899, 18.4640)) < 0.3
    assert all(p["id"] != "stacyjkowo" for p in DATA["places"])
    radlin = place("lesna_przygoda_radlin")
    assert radlin["town"] == "Radlin" and places.distance_km(radlin["lat"], radlin["lon"]) < 15
    assert places.distance_km(place("park_linowy_zory")["lat"], place("park_linowy_zory")["lon"]) < 20
    assert place("park_linowy_paruszowiec")["town"] == "Rybnik"


def test_free_is_true_false_or_missing_and_commercial_places_are_marked_paid():
    assert not places.validate(broken(free=False)) and not places.validate(broken(free=True))
    assert any("free" in x for x in places.validate(broken(free="tak")))
    assert any("free" in x for x in places.validate(broken(free=1)))
    for pid in ("legendia", "slaskie_zoo", "aquadrom", "funzeum_gliwice", "flypark_radlin", "zoo_ostrawa"):
        assert place(pid)["free"] is False, pid
    for pid in ("utopiec", "park_kuronia_sosnowiec", "park_linowy_zory"):
        assert place(pid)["free"] is True, pid
    # nic, co kosztuje, nie może być jednocześnie oznaczone jako darmowe
    assert not [p["id"] for p in DATA["places"] if p.get("free") is True and p["kind"] == "Zabawa i rozrywka"
                and "sala zabaw" in p["name"].lower()]


def test_range_is_up_to_100_km_and_czech_and_gliwice_points_are_where_they_should_be():
    assert places.MAX_KM == 100
    assert not places.validate(broken(lat=50.6, lon=19.4))   # ok. 82 km, od teraz dozwolone
    assert any("km od Rybnika" in x for x in places.validate(broken(lat=50.95, lon=19.9)))
    assert 25 < places.distance_km(place("zoo_ostrawa")["lat"], place("zoo_ostrawa")["lon"]) < 45
    assert 18 < places.distance_km(place("funzeum_gliwice")["lat"], place("funzeum_gliwice")["lon"]) < 30
    assert place("funzeum_gliwice")["lat"] != place("kolejkowo_gliwice")["lat"]   # ta sama galeria, osobne wejścia
    assert max(p["km"] for p in places.build(DATA, NOW)["places"]) <= 100


def test_city_statue_walks_are_not_on_the_list():
    assert "bajkowe_bielsko" not in {p["id"] for p in DATA["places"]}


def test_query_list_exists_and_keeps_the_rules():
    text = (ROOT / "data" / "places_queries.md").read_text(encoding="utf-8")
    for needle in ("głaz", "100 km", "Mapy Google", "Sprawdzone i odrzucone", "Do sprawdzenia"):
        assert needle in text, needle


def test_round_two_places_have_the_right_season_and_payment_marks():
    assert "maja do września" in place("zagroda_folwarczek_ustron")["season"]   # zimą zagroda jest zamknięta
    assert place("bajka_pana_kleksa")["free"] is False and place("park_w_deche_bielsko")["free"] is False
    assert "free" not in place("park_miejski_siewierz")                          # portal nie podaje ceny
    assert 75 < places.distance_km(place("park_ogrodzieniec")["lat"], place("park_ogrodzieniec")["lon"]) <= 100
    assert places.distance_km(place("bajtel_gruba_zabrze")["lat"], place("bajtel_gruba_zabrze")["lon"],
                              (place("luiza")["lat"], place("luiza")["lon"])) < 1


def test_round_three_places_are_where_they_should_be_and_marked():
    for pid in ("skalka_family_park", "dinopark_ostrava", "svet_techniky_ostrawa", "muzeum_hracek_ostrawa"):
        p = place(pid)
        assert 25 < places.distance_km(p["lat"], p["lon"]) <= 45, pid          # okolice Ostrawy
        assert "Czechy" in p["town"], pid
    for pid in ("laguna_jastrzebie", "kapielisko_zdroj_jastrzebie"):
        p = place(pid)
        assert places.distance_km(p["lat"], p["lon"]) < 20, pid                # Jastrzębie jest blisko
        assert p["kind"] == "Basen i kąpielisko" and p["free"] is False, pid
    assert place("laguna_jastrzebie")["indoor"] == "in"
    assert "free" not in place("szyszka_park_szczyrk")                          # portal nie podaje ceny
    assert 45 < places.distance_km(place("szczyrk_mountain_resort")["lat"], place("szczyrk_mountain_resort")["lon"]) <= 100
    assert "kwietnia do października" in place("dinopark_ostrava")["season"]


# Adresy, które sprawdziliśmy ręcznie i które przestały służyć swojemu obiektowi. Nie wracają do danych.
DEAD_HOSTS = ("stajnia.eu", "sztolniapstraga.pl", "sztolnialuiza.pl")


def test_no_link_points_to_a_site_that_is_known_to_be_dead_or_hijacked():
    for p in DATA["places"]:
        for field in (p.get("url"), (p.get("source") or {}).get("url")):
            host = re.sub(r"^https?://(www\.)?", "", str(field or "")).split("/")[0].lower()
            assert host not in DEAD_HOSTS, f"{p['id']}: {host} nie jest już stroną obiektu"


def test_object_link_is_not_just_the_tourist_portal_page_again():
    # Przycisk ze stroną ma prowadzić do obiektu. Portal turystyczny jest już w linii ze źródłem.
    for p in DATA["places"]:
        if p.get("url"):
            assert "slaskie.travel" not in p["url"], f"{p['id']}: przycisk i źródło to ten sam portal"


def test_link_label_is_short_and_needs_a_link():
    assert places.validate(DATA) == []
    bad = copy.deepcopy(DATA)
    bad["places"][0].pop("url", None)
    bad["places"][0]["url_label"] = "Opis"
    assert any("url_label bez url" in x for x in places.validate(bad))
    bad = copy.deepcopy(DATA)
    bad["places"][0]["url"] = "https://example.pl"
    bad["places"][0]["url_label"] = "x" * 41
    assert any("url_label" in x for x in places.validate(bad))


def test_google_place_ids_are_well_formed_and_match_the_source_link():
    """Przycisk „Otwórz w Google Maps” prowadzi do wizytówki, gdy jest place_id. Identyfikator ze źródła ma być ten sam."""
    with_id = [p for p in DATA["places"] if p.get("place_id")]
    assert len(with_id) >= 190
    for p in with_id:
        assert re.match(r"^ChIJ[A-Za-z0-9_-]{20,}$", p["place_id"]), p["id"]
        m = re.search(r"place_id:([A-Za-z0-9_-]+)", p["source"]["url"])
        if m:
            assert m.group(1) == p["place_id"], p["id"]
    ids = [p["place_id"] for p in with_id]
    assert len(ids) == len(set(ids)), "ten sam place_id przy dwóch różnych miejscach"


def test_validate_rejects_a_broken_place_id():
    data = copy.deepcopy(DATA)
    data["places"][0]["place_id"] = "nie-jest-identyfikatorem"
    assert any("place_id" in msg for msg in places.validate(data))


def test_map_links_use_the_google_listing_when_there_is_a_place_id():
    js = (ROOT / "site" / "miejsca.js").read_text(encoding="utf-8")
    assert "query_place_id=" in js and "destination_place_id=" in js


def test_gliwice_leśne_pin_is_on_toszecka_not_two_km_away():
    p = place("lesne_gliwice")
    assert abs(p["lat"] - 50.3284) < 0.002 and abs(p["lon"] - 18.6512) < 0.002


def test_workflow_stamps_scripts_with_a_version_so_phones_do_not_keep_old_code():
    wf = (ROOT / ".github" / "workflows" / "update.yml").read_text(encoding="utf-8")
    assert "?v=$v" in wf and "site/index.html" in wf


def test_karwina_zoo_points_to_the_zoo_listing_the_user_gave():
    p = place("park_bozeny_nemcove_karwina")
    assert p["place_id"] == "ChIJJSCYdxtVEUcRr02nrWrByC4"
    assert p["place_id"] in p["source"]["url"]


def test_places_that_google_reviews_call_closed_are_not_on_the_list_until_confirmed():
    ids = {p["id"] for p in DATA["places"]}
    assert not ids & {"silesia_linowy", "mini_linowy_chorzow", "park_miniatur_zywiec"}


def test_luiza_and_bajtel_gruba_use_the_museum_site_not_the_old_sztolnialuiza_domain():
    for pid in ("luiza", "bajtel_gruba_zabrze"):
        assert place(pid)["url"].startswith("https://kopalniaguido.pl/"), pid
        assert place(pid)["hours"]
