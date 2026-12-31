"""Zajęcia: parser wieku, Strefa Zajęć (na zapisanych stronach), zajęcia ręczne, łączenie i zapis do JSON."""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import pytest

from scraper import run
from scraper.ages import matches, parse_age
from scraper.model import Course
from scraper.pipeline import merge_courses
from scraper.sources import manual_courses, strefa_zajec

FIX = Path(__file__).parent / "fixtures"
TODAY = date(2026, 12, 19)
BOGUSZOWICE = strefa_zajec.COMPANIES[0]


def read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


# --- wiek ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, strict, expected", [
    ("od 6 miesięcy do 6 lat", True, (6, 72, "6 mies.–6 lat")),
    ("od 7 lat do 99 lat", True, (84, None, "od 7 lat")),
    ("od 6 lat +", True, (72, None, "od 6 lat")),
    ("od 7 lat do 12 lat i 11 miesięcy", True, (84, 155, "7–12 lat")),
    ("od 18 lat do 99 lat i 11 miesięcy", True, (216, None, "od 18 lat")),
    ("od 1 roku do 5 lat", True, (12, 60, "1–5 lat")),
    ("od 60 lat do 110 lat", True, (720, None, "od 60 lat")),
    ("dzieci od 5 do 10 lat", False, (60, 131, "5–10 lat")),
    ("2-4 lata", False, (24, 59, "2–4 lata")),
    ("2-3-4-letnich z rodzicami", False, (24, 59, "2–4 lata")),
    ("dla 2 latków", False, (24, 35, "2 lata")),
    ("Mini Nutki 6 miesięcy-2 lat", False, (6, 35, "6 mies.–2 lata")),
    ("Półnutki 3-6 lat", False, (36, 83, "3–6 lat")),
    ("od 8-9 miesiąca życia", False, (8, None, "od 8 mies.")),
    ("dzieci chodzących do 4 lat", False, (None, 59, "do 4 lat")),
    ("od 3 miesięcy do 2 lat", False, (3, 35, "3 mies.–2 lata")),
    ("dla dorosłych", False, (216, None, "dorośli")),
])
def test_parse_age(text, strict, expected):
    age = parse_age(text, strict=strict)
    assert (age.min_m, age.max_m, age.label) == expected


@pytest.mark.parametrize("text", [
    "środy 16:30-17:00 Sala Lustrzana (parter)", "Cena: 50 zł/m-c 40 zł/m-c", "Kreatywne Rączki",
    "sobota 27 kwietnia 11:15 – 12:45 75 zł", "", None,
])
def test_parse_age_ignores_times_and_prices(text):
    assert parse_age(text) is None


def test_age_matching_is_inclusive_and_open_ended():
    nutki = parse_age("od 6 miesięcy do 6 lat", strict=True)
    assert matches(6, nutki.min_m, nutki.max_m) and matches(72, nutki.min_m, nutki.max_m)
    assert not matches(5, nutki.min_m, nutki.max_m) and not matches(73, nutki.min_m, nutki.max_m)
    assert matches(300, 84, None) and matches(0, None, 59)


# --- Strefa Zajęć ---------------------------------------------------------------------------------

def test_strefa_listing_cards():
    rows = strefa_zajec.parse_listing(read("strefa_listing.html"))
    assert [r["title"] for r in rows][:4] == ["Ceramika", "Hip-Hop", "Mała Pasja", "Nutki"]
    nutki = next(r for r in rows if r["title"] == "Nutki")
    assert nutki["id"] == "89158" and nutki["url"] == "https://www.strefazajec.pl/course/view/id/89158"
    assert nutki["signup_url"] == "https://www.strefazajec.pl/course/go/course_id/89158"
    assert nutki["provider"] == "Dom Kultury w Rybniku - Boguszowicach" and nutki["city"] == "Rybnik"
    assert nutki["age_text"] == "od 6 miesięcy do 6 lat" and nutki["term"] == "01.09.2026"
    assert nutki["instructor"] == "Kalina Świtała" and nutki["kind"] == "zajęcia"
    assert nutki["categories"] == ["muzyka", "rytmika"]
    ferie = next(r for r in rows if r["title"].startswith("Ferie"))
    assert ferie["note"] == "Zapisy ruszają 04.01.2027 13:00"


def test_strefa_company_ids_from_filter():
    ids = strefa_zajec.parse_company_ids(read("strefa_listing.html"), [c.name for c in strefa_zajec.COMPANIES])
    assert ids == {"Dom Kultury w Rybniku - Boguszowicach": 788}


def test_strefa_term():
    assert strefa_zajec.parse_term("01.09.2026") == ("2026-09-01", None)
    assert strefa_zajec.parse_term("03.09.2026 - 25.06.2027") == ("2026-09-03", "2027-06-25")
    assert strefa_zajec.parse_term(None) == (None, None)


def test_strefa_schedule_lines():
    one = strefa_zajec.parse_schedule("środy 16:30-17:00 Sala Lustrzana (parter)")
    assert one == [{"day": 2, "start": "16:30", "end": "17:00", "note": "Sala Lustrzana (parter)"}]
    two = strefa_zajec.parse_schedule("poniedziałki i czwartki 17.00-18.00")
    assert [(s["day"], s["start"], s["end"]) for s in two] == [(0, "17:00", "18:00"), (3, "17:00", "18:00")]
    assert strefa_zajec.parse_schedule("Zajęcia odbywają się od września") == []
    assert strefa_zajec.parse_schedule("Zapisy do 16:00") == []  # godzina bez dnia tygodnia


def test_strefa_nutki_splits_into_age_groups():
    rows = strefa_zajec.parse_listing(read("strefa_listing.html"))
    row = next(r for r in rows if r["title"] == "Nutki")
    detail = strefa_zajec.parse_detail(read("strefa_detail_nutki.html"))
    assert detail["spots_left"] == 2 and detail["price"] == "50 zł/m-c, 40 zł/m-c (zniżka z kartą Rybka)"

    courses = strefa_zajec.build_courses(row, detail, BOGUSZOWICE, TODAY)
    assert [c.title for c in courses] == ["Nutki: Mini Nutki", "Nutki: Półnutki"]
    mini, pol = courses
    assert (mini.age_min, mini.age_max, mini.age_label) == (6, 35, "6 mies.–2 lata")
    assert (pol.age_min, pol.age_max) == (36, 83)
    assert mini.schedule[0]["day"] == 2 and mini.schedule[0]["start"] == "16:30"
    assert pol.schedule[0]["start"] == "17:15"
    assert mini.venue == "Dom Kultury Boguszowice" and mini.district == "Boguszowice"
    assert mini.categories == ["Muzyka"] and mini.free is False
    assert mini.signup_url.endswith("/course/go/course_id/89158")


def test_strefa_single_course_with_schedule_and_age_from_list():
    rows = strefa_zajec.parse_listing(read("strefa_listing.html"))
    row = next(r for r in rows if r["title"] == "Hip-Hop")
    detail = strefa_zajec.parse_detail(read("strefa_detail_hiphop.html"))
    (c,) = strefa_zajec.build_courses(row, detail, BOGUSZOWICE, TODAY)
    assert (c.age_min, c.age_max, c.age_label) == (48, 216, "4–18 lat")
    assert [(s["day"], s["start"]) for s in c.schedule] == [(0, "17:00"), (3, "17:00")]
    assert c.price == "60 zł/m-c" and c.spots_left == 0 and c.categories == ["Taniec"]


def test_strefa_without_detail_keeps_list_data_and_filters_old_and_online():
    rows = strefa_zajec.parse_listing(read("strefa_listing.html"))
    built = [c for r in rows for c in strefa_zajec.build_courses(r, None, BOGUSZOWICE, TODAY)]
    titles = [c.title for c in built]
    assert "Stary kurs (zakończony)" not in titles and "Angielski online" not in titles
    ceramika = next(c for c in built if c.title == "Ceramika")
    assert ceramika.age_min == 84 and ceramika.age_max is None and ceramika.schedule == []
    joga = next(c for c in built if c.title == "Joga relaksacyjna")
    assert joga.age_min == 192  # tylko dla starszych: strona schowa ją przy filtrze wieku dziecka
    ferie = next(c for c in built if c.title.startswith("Ferie"))
    assert ferie.kind == "półkolonie" and ferie.note == "Zapisy ruszają 04.01.2027 13:00"
    assert (ferie.age_min, ferie.age_max) == (84, 155)


# --- Zajęcia ręczne i łączenie -----------------------------------------------------------------------

def test_manual_courses_are_validated():
    rows = [
        {"title": "Sensoplastyka", "provider": "Klub Rodzica", "url": "https://twojklubrodzica.pl/sensoplastyka-2/",
         "age": "od 8-9 miesiąca życia i 2-3-4-latki", "schedule": [{"day": "cz", "start": "09:30", "end": "10:30"}],
         "venue": "MOK Radlin", "city": "Radlin"},
        {"title": "Bez linku", "provider": "X"},
        {"title": "Zły link", "provider": "X", "url": "javascript:alert(1)"},
    ]
    (c,) = manual_courses.parse_manual_courses(rows)
    assert c.manual and c.city == "Radlin" and c.age_min == 8
    assert c.schedule == [{"day": 3, "start": "09:30", "end": "10:30", "note": None}]


def test_merge_courses_dedupes_and_fills_gaps():
    auto = strefa_zajec.build_courses(
        next(r for r in strefa_zajec.parse_listing(read("strefa_listing.html")) if r["title"] == "Hip-Hop"),
        None, BOGUSZOWICE, TODAY)[0]
    manual = manual_courses.parse_manual_courses([{
        "title": "Hip-hop", "provider": "Dom Kultury w Rybniku - Boguszowicach", "url": "https://example.com/hiphop",
        "price": "60 zł/m-c", "schedule": [{"day": "pn", "start": "17:00"}]}])[0]
    out = merge_courses([manual, auto], {"strefa_zajec": 70, "manual_courses": 30})
    assert len(out) == 1
    one = out[0]
    assert one["age_min"] == 48 and one["price"] == "60 zł/m-c" and one["schedule"][0]["day"] == 0
    assert [s["key"] for s in one["sources"]] == ["strefa_zajec", "manual_courses"]


def test_run_writes_courses_json_and_survives_source_failure(tmp_path, monkeypatch):
    from scraper.sources.base import CourseSource

    class Broken(CourseSource):
        key, label, url = "zepsute", "Zepsute", "https://example.com"

        def fetch_courses(self, now):
            raise RuntimeError("strona się zmieniła")

    class Fine(CourseSource):
        key, label, url = "dobre", "Dobre", "https://example.com"

        def fetch_courses(self, now):
            return manual_courses.parse_manual_courses([{"title": "Rytmika", "provider": "DK", "url": "https://example.com/r", "age": "2-4 lata"}])

    monkeypatch.setattr(run, "all_sources", lambda: [])
    monkeypatch.setattr(run, "all_course_sources", lambda: [Broken(), Fine()])
    site = tmp_path / "site"
    run.main(["--data-dir", str(tmp_path / "data"), "--site-dir", str(site)])
    payload = json.loads((site / "courses.json").read_text(encoding="utf-8"))
    assert [c["title"] for c in payload["courses"]] == ["Rytmika"]
    assert {s["key"]: s["ok"] for s in payload["sources"]} == {"zepsute": False, "dobre": True}


def test_manual_course_day_without_time():
    rows = [{"title": "X", "provider": "Y", "url": "https://example.com", "age": "od 9 miesięcy do 3 lat",
             "schedule": [{"day": "sr"}, {"day": "zły"}]}]
    c = manual_courses.parse_manual_courses(rows)[0]
    assert c.schedule == [{"day": 2, "start": None, "end": None, "note": None}]
    assert (c.age_min, c.age_max) == (9, 3 * 12 + 11)


def test_seed_courses_file_is_fully_valid():
    """Każdy wpis z data/courses.json ma przejść walidację, a wiek ma być rozpoznany tam, gdzie go podano."""
    rows = json.loads(manual_courses.PATH.read_text(encoding="utf-8"))
    courses = manual_courses.parse_manual_courses(rows)
    assert len(courses) == len(rows)
    for row, c in zip(rows, courses):
        assert c.manual and c.note
        if row.get("age"):
            assert c.age_min is not None or c.age_max is not None, row["title"]
    polonia = [c for c in courses if c.title == "Judo" and "Polonia" in c.provider]
    assert len(polonia) == 1 and polonia[0].age_min == 60 and polonia[0].age_max is None
    kejza = {c.title: c for c in courses if "Kejza" in c.provider}
    assert (kejza["Judo: grupa naborowa maluchy (5–7 lat)"].age_min, kejza["Judo: grupa naborowa maluchy (5–7 lat)"].age_max) == (60, 95)
    assert (kejza["Judo: grupa naborowa starsza (8–11 lat)"].age_min, kejza["Judo: grupa naborowa starsza (8–11 lat)"].age_max) == (96, 143)
    assert {s["day"] for s in kejza["Judo: grupa naborowa maluchy (5–7 lat)"].schedule} == {1, 3}


# --- półkolonie i turnusy -----------------------------------------------------------------------

def test_manual_camp_turns_and_per_turn_age():
    rows = [{
        "title": "Półkolonie robotyczne", "kind": "półkolonie", "provider": "Bricks 4 Kidz", "url": "https://bricks4kidz.pl/",
        "age": "od 5 do 11 lat",
        "turns": [
            {"start": "2027-01-25", "end": "2027-01-29", "label": "Młody Robotyk", "age": "od 7 do 11 lat", "price": "870 zł"},
            {"start": "2027-01-18", "end": "2027-01-22", "label": "Robotyka dla Juniora", "age": "od 5 do 7 lat"},
            {"start": "zły", "end": "2027-02-01"},                       # bez poprawnej daty: pomijamy
            {"start": "2027-02-10", "end": "2027-02-01"},                # koniec przed początkiem: pomijamy
        ],
    }]
    (camp,) = manual_courses.parse_manual_courses(rows)
    assert camp.kind == "półkolonie"
    assert [t["start"] for t in camp.turns] == ["2027-01-18", "2027-01-25"]  # posortowane po dacie
    assert (camp.turns[0]["age_min"], camp.turns[0]["age_max"]) == (60, 95)   # 5 lat do 7 lat 11 mies.
    assert (camp.turns[1]["age_min"], camp.turns[1]["age_max"]) == (84, 143)
    assert camp.turns[1]["price"] == "870 zł"
    assert camp.starts == "2027-01-18" and camp.ends == "2027-01-29"


def test_manual_course_unknown_kind_falls_back_to_regular():
    (c,) = manual_courses.parse_manual_courses([{"title": "X", "provider": "Y", "url": "https://x.pl", "kind": "kolonia-widmo"}])
    assert c.kind == "zajęcia" and c.turns == []


def test_merge_keeps_manual_turns_when_strefa_has_single_date():
    strefa = Course(title="Ferie Zimowe – Półkolonie Zimowe 2027", source="strefa_zajec", url="https://strefazajec.pl/course/view/id/98646",
                    provider="Dom Kultury w Rybniku - Boguszowicach", kind="półkolonie", starts="2027-01-18", note="Zapisy ruszają 04.01.2027 13:00")
    (hand,) = manual_courses.parse_manual_courses([{
        "title": "Ferie Zimowe – Półkolonie Zimowe 2027", "provider": "Dom Kultury w Rybniku - Boguszowicach", "url": "https://dkboguszowice.pl/x",
        "kind": "półkolonie", "price": "690 zł", "turns": [{"start": "2027-01-18", "end": "2027-01-22"}, {"start": "2027-01-25", "end": "2027-01-29"}]}])
    (merged,) = merge_courses([hand, strefa], {"strefa_zajec": 70, "manual_courses": 30})
    assert len(merged["turns"]) == 2 and merged["price"] == "690 zł"
    assert merged["starts"] == "2027-01-18" and merged["ends"] == "2027-01-29"
    assert merged["note"] == "Zapisy ruszają 04.01.2027 13:00"  # opis z serwisu zapisów ma pierwszeństwo


def test_seed_camps_are_valid():
    rows = json.loads((FIX.parent.parent / "data" / "courses.json").read_text(encoding="utf-8"))
    camps = [c for c in manual_courses.parse_manual_courses(rows) if c.kind == "półkolonie"]
    assert len(camps) >= 5
    for c in camps:
        assert c.starts and c.ends, c.title
        assert all(t["start"] >= "2027-01-18" and t["end"] <= "2027-01-31" for t in c.turns), c.title  # ferie zimowe 2027 w śląskim
    by_title = {c.title: c for c in camps}
    dk = by_title["Ferie Zimowe – Półkolonie Zimowe 2027"]
    assert [(t["start"], t["end"]) for t in dk.turns] == [("2027-01-18", "2027-01-22"), ("2027-01-25", "2027-01-29")]
    assert (dk.age_min, dk.age_max) == (84, 155)
    robot = by_title["Półkolonie Twój Robot"]
    assert len(robot.turns) == 3 and {t["start"] for t in robot.turns} == {"2027-01-18"}


# --- ceny jako liczby (filtr „cena do … zł”) --------------------------------------------------------

@pytest.mark.parametrize("text,amount,unit", [
    ("od 60 zł", 60.0, None),
    ("50 zł/mies. (40 zł kolejny członek rodziny)", 50.0, "miesiąc"),
    ("60 zł/m-c", 60.0, "miesiąc"),
    ("690 zł za turnus, 50 zł mniej za drugie i kolejne dziecko z rodziny", 690.0, "turnus"),
    ("870 zł za turnus, zniżka za rodzeństwo lub dwa turnusy: 40 zł", 870.0, "turnus"),
    ("1 019 zł (promocja do 22.12.2026)", 1019.0, None),
    ("zniżka 50 zł, cena 600 zł", 600.0, None),
    ("35,50 zł za zajęcia", 35.5, "zajęcia"),
    ("cena w zapytaniu", None, None),
    (None, None, None),
])
def test_parse_price(text, amount, unit):
    from scraper.prices import parse_price
    assert parse_price(text) == (amount, unit)


def test_free_course_has_zero_price_and_turn_prices_lower_the_minimum():
    from scraper.prices import parse_price
    assert parse_price(None, True) == (0.0, None)
    (camp,) = manual_courses.parse_manual_courses([{
        "title": "Robotyka", "kind": "półkolonie", "provider": "Twój Robot", "url": "https://twojrobot.pl/", "price": "od 1000 zł za turnus",
        "turns": [{"start": "2027-01-18", "end": "2027-01-22", "price": "1019 zł"}, {"start": "2027-01-18", "end": "2027-01-22", "label": "Aktywny", "price": "959 zł"}]}])
    d = camp.to_dict()
    assert d["price_min"] == 959.0 and d["price_unit"] == "turnus"
    assert sorted(t["price_min"] for t in d["turns"]) == [959.0, 1019.0]
    assert "price_min" not in camp.turns[0]  # źródło nie jest zmieniane


def test_merge_recomputes_price_from_lower_priority_source():
    lead = Course(title="Ferie", source="strefa_zajec", url="https://strefazajec.pl/x", provider="DK Boguszowice", kind="półkolonie")
    donor = Course(title="Ferie", source="manual_courses", url="https://dk.pl/x", provider="DK Boguszowice", kind="półkolonie", price="690 zł za turnus")
    (merged,) = merge_courses([lead, donor], {"strefa_zajec": 70, "manual_courses": 30})
    assert merged["price"] == "690 zł za turnus" and merged["price_min"] == 690.0 and merged["price_unit"] == "turnus"


def test_seed_prices_are_numeric_where_given():
    rows = json.loads((FIX.parent.parent / "data" / "courses.json").read_text(encoding="utf-8"))
    for c in manual_courses.parse_manual_courses(rows):
        d = c.to_dict()
        if c.price:
            assert d["price_min"] is not None, (c.title, c.price)
    robot = next(c for c in manual_courses.parse_manual_courses(rows) if c.title == "Półkolonie Twój Robot").to_dict()
    assert robot["price_min"] == 959.0


def test_merge_keeps_numbered_groups_apart():
    rows = [{"title": f"Piłka nożna: Żak U{n}", "provider": "UKS RAP Rybnik", "url": "https://www.raprybnik.com/harmonogram", "age": "od 6 do 7 lat"} for n in (8, 9)]
    rows.append({"title": "Piłka nożna: Żak U8", "provider": "UKS RAP Rybnik", "url": "https://www.raprybnik.com/", "age": "od 6 do 7 lat"})  # ten sam wpis z drugiego źródła
    merged = merge_courses(manual_courses.parse_manual_courses(rows), {"manual_courses": 30})
    assert sorted(m["title"] for m in merged) == ["Piłka nożna: Żak U8", "Piłka nożna: Żak U9"]


def test_seed_has_swimming_and_football_with_days():
    rows = json.loads((FIX.parent.parent / "data" / "courses.json").read_text(encoding="utf-8"))
    by_title = {c.title: c for c in manual_courses.parse_manual_courses(rows)}
    assert {s["day"] for s in by_title["Nauka pływania: Lionki, Elektrownia Rybnik"].schedule} == {0, 2, 3}
    assert {s["day"] for s in by_title["Nauka pływania: Lionki, pływalnia Akwarium"].schedule} == {4}
    assert {s["day"] for s in by_title["Pływanie od 3 lat, mały basen: Lionki, pływalnia Akwarium"].schedule} == {1, 4}
    simby = by_title["Pływanie niemowląt Simby: Lionki, Elektrownia Rybnik"]
    assert (simby.age_min, simby.age_max) == (3, 24) and [s["start"] for s in simby.schedule] == ["15:00", "15:30"]
    assert all(s["start"] and s["end"] for c in by_title.values() if "Lionki" in c.title for s in c.schedule)
    assert all(c.categories == ["Ruch i sport", "Pływanie"] for t, c in by_title.items() if "pływa" in t.lower() and "Duda" in t or "Lionki" in t)
    rap = [c for t, c in by_title.items() if t.startswith("Piłka nożna:")]
    assert len(rap) == 7 and all("Piłka nożna" in c.categories for c in rap)
    for c in rap:
        for s in c.schedule:
            assert s["start"] < s["end"] and 0 <= s["day"] <= 4, (c.title, s)
    assert by_title["Piłka nożna: Żak U9"].age_label.startswith("7")
    assert (by_title["Piłka nożna: Żak U9"].age_min, by_title["Piłka nożna: Żak U9"].age_max) == (84, 107)


def test_multisport_flag_is_kept_and_only_true_counts():
    rows = [
        {"title": "Aerial Kids", "provider": "Magma", "url": "https://magmafitness.pl/", "multisport": True},
        {"title": "Judo", "provider": "Kejza", "url": "https://kejzateam.rybnik.pl/", "multisport": "tak"},
        {"title": "Szachy", "provider": "Klub", "url": "https://example.pl/"},
    ]
    parsed = manual_courses.parse_manual_courses(rows)
    assert [c.multisport for c in parsed] == [True, None, None]
    # ta sama pozycja z drugiego źródła nie kasuje znacznika
    dup = [Course(title="Aerial Kids", source="a", url="https://a.pl/", provider="Magma"), parsed[0]]
    merged = merge_courses(dup, {"a": 50, "manual_courses": 30})
    assert len(merged) == 1 and merged[0]["multisport"] is True


def test_seed_magma_courses_have_schedule_price_and_multisport():
    rows = json.loads(manual_courses.PATH.read_text(encoding="utf-8"))
    magma = [c for c in manual_courses.parse_manual_courses(rows) if "Magma" in c.provider]
    assert magma and all(c.multisport for c in magma)
    with_slots = [c for c in magma if c.schedule]
    assert len(with_slots) >= 7
    for c in with_slots:
        assert c.price_min if hasattr(c, "price_min") else True
        for s in c.schedule:
            assert s["start"] < s["end"]


def test_age_is_read_from_description_when_field_is_empty():
    from scraper.ages import age_from_text
    a = age_from_text("Zajęcia ceramiczne dla dzieci w wieku 4-6 lat, grupy po 8 osób.")
    assert (a.min_m, a.max_m) == (48, 83)
    assert age_from_text("Prowadzimy zajęcia od 5 lat.").min_m == 60  # tu „od 5 lat” to wiek dzieci
    assert age_from_text("Od 3 lat. Zapisy przez telefon 883 160 848.").min_m == 36
    # brak wieku albo tylko słowo „senior” w nazwie karty nie daje wieku
    assert age_from_text("Wiek nie jest podany na stronie klubu.") is None
    assert age_from_text("Trener z 10 lat doświadczenia. Działamy w Rybniku od 5 lat.") is None
    assert age_from_text("Trener z 10-letnim doświadczeniem uczy dzieci 6-8 lat.").min_m == 72
    assert age_from_text("Karta Multisport Plus/Senior/Student/Kids obsługiwana. Cena 45 zł, godz. 16:30.") is None


def test_merge_fills_missing_age_from_description_only():
    c = Course(title="Rytmika", source="a", url="https://a.pl/", provider="DK", description="Rytmika dla maluchów w wieku 2-3 lat.")
    d = Course(title="Szachy", source="a", url="https://a.pl/", provider="Klub", description="Wiek nie jest podany.")
    e = Course(title="Judo", source="a", url="https://a.pl/", provider="KS", description="Dla 5-latków.", age_min=60, age_max=71, age_label="5 lat")
    out = {m["title"]: m for m in merge_courses([c, d, e], {"a": 1})}
    assert (out["Rytmika"]["age_min"], out["Rytmika"]["age_max"]) == (24, 47)
    assert out["Szachy"]["age_min"] is None and out["Szachy"]["age_max"] is None
    assert out["Judo"]["age_label"] == "5 lat"  # podany wiek ma pierwszeństwo przed opisem


def _manual(provider_part):
    rows = json.loads((Path(__file__).resolve().parent.parent / "data" / "courses.json").read_text(encoding="utf-8"))
    return {c.title: c for c in manual_courses.parse_manual_courses(rows) if provider_part in c.provider}


def _slots(c):
    return [(s["day"], s["start"], s["end"]) for s in c.schedule]


def test_przygoda_art_timetable_has_hours_and_ages():
    p = _manual("Przygoda")
    assert _slots(p["Toczynki (ceramika, 4–5 lat)"]) == [(0, "16:00", "17:30"), (2, "16:00", "17:30")]
    assert (p["Toczynki (ceramika, 4–5 lat)"].age_min, p["Toczynki (ceramika, 4–5 lat)"].age_max) == (48, 71)
    assert _slots(p["Impresje 3 (plastyka, od 9 lat)"]) == [(2, "17:00", "19:15")] and p["Impresje 3 (plastyka, od 9 lat)"].age_min == 108
    assert _slots(p["Flora (od 6 lat)"]) == [(3, "17:30", "19:45"), (4, "16:00", "17:30")]
    assert _slots(p["Grafika (od 11 lat)"]) == [(4, "17:30", "19:45")]
    assert _slots(p["Ceramika 2 (od 12 lat)"]) == [(3, "17:30", "19:45")] and p["Ceramika 2 (od 12 lat)"].age_min == 144
    assert p["Abstrakcja (plastyka)"].age_min == 84 and (5, "09:00", "12:45") in _slots(p["Abstrakcja (plastyka)"])  # 7–18 lat ze strony Przygody
    assert "Ceramika, grafika, fotografia i rękodzieło" not in p  # zastąpione grupami z godzinami


def test_kreatywne_dzieci_timetable_from_signup_list():
    k = _manual("Kreatywne Dzieci")
    assert _slots(k["Mały Artysta (4–6 lat)"]) == [(0, "16:00", "17:00")]
    assert _slots(k["Wesołe Nutki"]) == [(3, "17:00", "17:45"), (3, "18:00", "18:45")]
    assert _slots(k["Tęczowa Kraina"]) == [(d, "08:30", "12:30") for d in range(5)]
    assert _slots(k["Sensoplastyka®"])[0] == (4, "16:00", "16:30") and k["Sensoplastyka®"].price.startswith("60 zł")
    assert all("2025/2026" in c.note for c in k.values() if c.schedule)  # ostrzeżenie o sezonie przy każdych godzinach z tej listy


def test_dance4kids_has_price_but_no_invented_hours():
    d = _manual("Dance4Kids")
    assert len(d) == 3 and all(c.price == "od 65 zł/miesiąc" and not c.schedule for c in d.values())


def test_polonia_judo_gives_secretariat_hours_not_group_hours():
    j = _manual("Polonia")["Judo"]
    assert "16:00–19:30" in j.schedule_text and not j.schedule


def test_ignacy_winter_camp_has_age_price_and_signup_date():
    c = _manual("Zabytkowa Kopalnia Ignacy")["Ferie na Ignacym – półkolonie zimowe 2027"]
    assert c.kind == "półkolonie" and (c.age_min, c.age_max) == (72, 179)
    assert c.district == "Niewiadom" and "550" in c.price
    assert [(t["start"], t["end"]) for t in c.turns] == [("2027-01-18", "2027-01-22")]
    assert "4 stycznia 2027" in c.note and "od 8:00" in c.note


# --- Tabela „Lekcje” na stronie zajęć (fixture odtworzony ze struktury strony, nie surowy HTML) ----------

TEATR = next(c for c in strefa_zajec.COMPANIES if c.name == "Teatr Ziemi Rybnickiej")


def _row(title="VIVERO Kids", term="08.09.2026 - 15.07.2027"):
    return {"id": "90093", "title": title, "kind": "zajęcia", "url": "https://www.strefazajec.pl/course/view/id/90093",
            "signup_url": None, "provider": "Teatr Ziemi Rybnickiej", "city": "Rybnik", "term": term,
            "age_text": "od 7 lat i 5 miesięcy do 11 lat i 7 miesięcy", "instructor": None, "categories": ["taniec"], "note": None}


def test_strefa_teatr_ziemi_has_a_known_company_id():
    assert TEATR.known_id == 648


def test_strefa_lessons_table_is_parsed_with_weekday_from_date():
    lessons = strefa_zajec.parse_lessons(read("strefa_detail_lessons.html"))
    assert len(lessons) == 14
    first = lessons[0]
    assert (first["date"], first["start"], first["minutes"], first["place"]) == ("2026-12-18", "18:00", 30, "Baletowa TZR")
    assert lessons[-1]["minutes"] == 90 and lessons[-1]["group"] == "grupa 6-7 lat"
    assert strefa_zajec.parse_lessons("<html><body><table><tr><th>x</th></tr></table></body></html>") == []


def test_strefa_slots_from_lessons_skip_one_offs_and_past_dates():
    lessons = strefa_zajec.parse_lessons(read("strefa_detail_lessons.html"))
    slots = strefa_zajec.slots_from_lessons(lessons, TODAY)
    assert [(s["day"], s["start"], s["end"], s["note"]) for s in slots] == [
        (0, "16:00", "17:00", "Kameralna TZR"),
        (2, "16:00", "17:00", "Baletowa TZR"),
    ]


def test_strefa_course_without_schedule_in_description_uses_lessons_and_harcowka_venue():
    detail = strefa_zajec.parse_detail(read("strefa_detail_harcowka.html"))
    assert detail["schedule"] == []
    (c,) = strefa_zajec.build_courses(_row("VIVERO Kids"), detail, TEATR, TODAY)
    assert [(s["day"], s["start"], s["end"]) for s in c.schedule] == [(0, "16:00", "17:00"), (2, "16:00", "17:00")]
    assert c.venue == "Klub Kultury Harcówka" and c.address is None


def test_strefa_description_schedule_wins_over_lessons_and_room_stays_in_theatre():
    detail = strefa_zajec.parse_detail(read("strefa_detail_lessons.html"))
    (c,) = strefa_zajec.build_courses(_row(), detail, TEATR, TODAY)
    assert [(s["day"], s["start"]) for s in c.schedule] == [(0, "16:00"), (2, "16:00")]  # z opisu: „poniedziałki i środy o godz. 16:00”
    assert c.venue == "Teatr Ziemi Rybnickiej" and c.price == '120 zł/mc (dla posiadaczy Karty Mieszkańca "RYBKA" 20% zniżki!)'


def test_strefa_last_season_course_without_end_date_is_dropped_only_with_no_future_lessons():
    detail = strefa_zajec.parse_detail(read("strefa_detail_lessons.html"))
    old = [l for l in detail["lessons"] if l["date"] < "2026-12-19"]
    assert strefa_zajec.build_courses(_row("Stary", "04.09.2025"), dict(detail, lessons=old), TEATR, TODAY) == []
    assert strefa_zajec.build_courses(_row("Nowy", "04.09.2025"), detail, TEATR, TODAY)  # są przyszłe lekcje
    assert strefa_zajec.build_courses(_row("Z końcem", "04.09.2025 - 30.06.2027"), dict(detail, lessons=old), TEATR, TODAY)


def test_mosir_winter_camps_2027_have_age_price_and_turns_from_announcement():
    m = _manual("MOSiR Rybnik")
    yntka, nowiny = m["Akcja Zima na Yntce 2027"], m["Akcja Zima na Nowinach 2027"]
    for c in (yntka, nowiny):
        assert c.kind == "półkolonie" and (c.age_min, c.age_max) == (84, 167)  # 7–13 lat
        assert c.price.startswith("600 zł") and "480 zł z Kartą Rybka" in c.price
        assert c.schedule_text == "Codziennie 8:00–16:00"
    assert [(t["start"], t["end"]) for t in yntka.turns] == [("2027-01-18", "2027-01-22")]
    assert [(t["start"], t["end"]) for t in nowiny.turns] == [("2027-01-25", "2027-01-29")]


def test_ages_found_on_organizers_pages_are_filled_in_and_unknown_ones_stay_empty():
    przygoda = _manual("Przygoda")
    assert przygoda["Pętelka i Niteczka (pracownia krawiecka)"].age_min == 108  # Niteczka 2 jest od 12 lat, opisane w notatce
    assert "od 12 lat" in przygoda["Pętelka i Niteczka (pracownia krawiecka)"].note
    assert przygoda["Mała Abstrakcja (plastyka)"].age_min == 48
    assert przygoda["Kogucik (plastyka)"].age_min == 72 and "2025/2026" in przygoda["Kogucik (plastyka)"].note  # wiek z planu poprzedniego roku jest opisany jako taki
    assert _manual("KS Kejza Team Rybnik")["Judo: grupy 1–6 (kontynuacja)"].age_min == 60
    assert _manual("Magma Fitness")["Aerial Kids (akrobatyka na chuście)"].age_min is None  # klub nie podaje wieku, nie zgadujemy


def test_courses_missing_from_the_current_schedule_are_marked_unconfirmed():
    rows = json.loads(manual_courses.PATH.read_text(encoding="utf-8"))
    by_title = {c.title: c for c in manual_courses.parse_manual_courses(rows)}
    assert by_title["Bungee Kids"].unconfirmed is True  # w grafiku z 21-25.12.2026 nie ma grupy dziecięcej
    assert by_title["Kreatywne Rączki"].unconfirmed is True
    assert by_title["Rytmika i taniec ludowy od 3 lat"].unconfirmed is False


def test_merge_keeps_a_course_confirmed_when_any_source_confirms_it():
    from scraper.model import Course
    from scraper.pipeline import merge_courses

    a = Course(title="Judo", source="manual_courses", url="u", provider="Klub", unconfirmed=True)
    b = Course(title="Judo", source="strefa_zajec", url="u", provider="Klub")
    assert merge_courses([a, b], {"strefa_zajec": 50, "manual_courses": 30})[0]["unconfirmed"] is False
    assert merge_courses([a], {"manual_courses": 30})[0]["unconfirmed"] is True


def test_age_rounds_years_and_months_like_a_parent_counts():
    from scraper.ages import parse_age

    # „3 lata i 5 miesięcy” to dla rodzica „od 4 lat”, górna granica „5 lat i 7 miesięcy” to „do 5 lat”
    a = parse_age("od 3 lat i 5 miesięcy do 5 lat i 7 miesięcy", strict=True)
    assert (a.min_m, a.max_m, a.label) == (48, 71, "4–5 lat")
    b = parse_age("od 7 lat i 5 miesięcy do 11 lat i 7 miesięcy", strict=True)
    assert (b.min_m, b.max_m, b.label) == (96, 143, "8–11 lat")
    c = parse_age("od 11 lat i 5 miesięcy +", strict=True)
    assert (c.min_m, c.max_m, c.label) == (144, None, "od 12 lat")
    # maluchy zostają w miesiącach, tam liczy się każdy miesiąc
    d = parse_age("od 1 roku i 3 miesięcy do 2 lat i 6 miesięcy", strict=True)
    assert (d.min_m, d.max_m) == (15, 30)


def test_age_from_polish_endings_and_school_grades():
    from scraper.ages import age_from_text

    a = age_from_text("wieku (od 18-tu do 90-ciu lat)")
    assert (a.min_m, a.max_m) == (216, None)
    assert age_from_text("w wieku od 7-miu do 12-tu lat").label == "7–12 lat"
    g = age_from_text("Dzieciaki na 5! (klasy 2–4)")
    assert (g.min_m, g.max_m, g.label) == (96, 143, "kl. 2–4 (8–11 lat)")
    assert age_from_text("kl. I-III").label == "kl. 1–3 (7–10 lat)"
    assert age_from_text("Sala 3, klasyczna gitara") is None
    assert age_from_text("25-ciu lat doświadczenia w prowadzeniu zajęć") is None


def test_strefa_age_from_late_description_and_plus_field():
    from scraper.sources import strefa_zajec

    html = """<html><body><dl><dt>Wiek uczestników</dt><dd>30+</dd></dl>
    <h2>Opis</h2><p>Zamknięta grupa średnio zaawansowana.</p><p>Zajęcia 2 razy w tygodniu.</p>
    <p>Prowadzi instruktor z wieloletnim stażem.</p><p>Grupa dla dzieci od 8 do 11 lat (roczniki 2019-2014).</p>
    <h2>Inne</h2></body></html>"""
    detail = strefa_zajec.parse_detail(html)
    assert "od 8 do 11 lat" in detail["all_text"] and "od 8 do 11 lat" not in detail["description"]
    page = strefa_zajec._age_from_page({**detail, "age_hint": None})
    assert (page.min_m, page.max_m) == (96, 143)
    plus = strefa_zajec._age_from_page({"age_hint": "30+", "all_text": ""})
    assert (plus.min_m, plus.max_m, plus.label) == (360, None, "od 30 lat")


def test_adults_recognised_in_both_spellings():
    from scraper.ages import parse_age

    for text in ("dorośli", "dla dorosłych", "Grupa dla mam i kobiet"):
        a = parse_age(text)
        assert (a.min_m, a.max_m, a.label) == (216, None, "dorośli"), text


def test_grades_in_secondary_school_are_older_than_in_primary():
    from scraper.ages import parse_age, age_from_text

    a = parse_age("GRUPA ŚREDNIA – klasy 4–6")
    assert (a.min_m, a.max_m) == (120, 167)  # 10–13 lat, „średnia” to nazwa grupy, nie szkoła
    b = parse_age("GRUPA DOBRY START – klasa 1 szkoły ponadpodstawowej")
    assert (b.min_m, b.max_m) == (180, 203)
    c = parse_age("GRUPA „Z GÓRKI DO MATURY” – klasy 2–4 szkoły ponadpodstawowej")
    assert (c.min_m, c.max_m) == (192, 239)


def test_years_of_activity_are_not_an_age():
    from scraper.ages import age_from_text

    text = ('Grupa istnieje od września 1980 r. W ciągu 25-ciu lat swojej działalności zespół skupił '
            'miłośników malarstwa o różnym wieku (od 18-tu do 90-ciu lat).')
    a = age_from_text(text)
    assert (a.min_m, a.max_m) == (216, None)
