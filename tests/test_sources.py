import json
from datetime import datetime
from pathlib import Path

from scraper import pipeline
from scraper.model import TZ
from scraper.sources import biblioteka, dk_chwalowice, galeria_rzeczna, ical, kopalnia_ignacy, manual, mok_radlin, mok_zory, rybnik_eu, teatr_ziemi, tribe
from scraper.textutil import classify, detect_district, detect_free, sentence_case

FIX = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 18, 22, 0, tzinfo=TZ)


def read(name):
    return (FIX / name).read_text(encoding="utf-8")


# --- rybnik.eu ---------------------------------------------------------------

def test_rybnik_list_and_detail():
    items = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))
    assert len(items) == 7
    assert items[0].title == "Leszek Możdżer Solo"
    assert items[0].url == "https://www.rybnik.eu/czas-wolny/kalendarz-wydarzen/wydarzenie/leszek-mozdzer-solo"
    assert items[0].start.isoformat() == "2027-01-24T17:00:00+01:00"
    assert items[-1].title == "„Historie miłosne”"  # encje HTML zamienione

    detail = rybnik_eu.parse_detail(read("rybnik_detail.html"))
    assert detail["venue"] == "Teatr Ziemi Rybnickiej"
    assert "Plac Teatralny" in detail["address"]
    assert detail["ticket_url"].startswith("https://bilety.teatrziemirybnickiej.pl")
    assert detail["image"].endswith("Rybnik.jpg")
    assert "KUP BILET" not in detail["description"]

    ev = rybnik_eu.build_event(items[0], detail)
    assert ev.district == "Śródmieście"
    assert ev.free is False  # jest link do biletów
    assert "Koncerty" in ev.categories


def test_rybnik_event_without_detail_still_builds():
    item = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))[2]
    ev = rybnik_eu.build_event(item, None)
    assert ev.venue is None and ev.free is None
    assert "Dla dzieci" in ev.categories  # „Ferie”


# --- DK Chwałowice -----------------------------------------------------------

def test_chwalowice_repertuar():
    events = dk_chwalowice.parse_repertuar(read("dkchwalowice_repertuar.html"), NOW)
    titles = [e.title for e in events]
    assert "Jarmark staroci i rękodzieła" in titles
    assert "Chwałowicki Koncert Noworoczny" in titles
    assert not any("spektakl dla dzieci" in t.lower() for t in titles)  # impreza zamknięta
    by = {e.title: e for e in events}

    jarmark = by["Jarmark staroci i rękodzieła"]
    assert jarmark.start == datetime(2027, 1, 9, 7, 0, tzinfo=TZ)
    assert jarmark.free is True and jarmark.venue == "Rybnicki Deptak"

    koncert = by["Chwałowicki Koncert Noworoczny"]
    assert koncert.venue.startswith("Sanktuarium") and koncert.district == "Chwałowice"

    standup = by["Stand-Up Cezary Jurkiewicz"]
    assert standup.free is False and standup.ticket_url.startswith("https://www.kupbilecik.pl")
    assert by["Koncert \"Best Film Soundtracks\""].free is False  # cena w złotówkach

    plejada = by["Plejada Fajnych Filmów"]
    assert plejada.start == datetime(2027, 2, 3, 0, 0, tzinfo=TZ) and plejada.has_time is False


# --- Tribe (DK Boguszowice) --------------------------------------------------

def test_tribe_parser():
    payload = json.loads(read("tribe_boguszowice.json"))
    events = tribe.parse_events(payload, "dk_boguszowice", "Rybnik", "Dom Kultury Boguszowice", None, "Boguszowice")
    a, b = events
    assert a.title == "Ogólnopolski Konkurs Plastyczny – „MÓJ PRZYJACIEL WYOBRAŹNIA”"
    assert a.free is True and a.venue == "Dom Kultury Boguszowice" and a.district == "Boguszowice"
    assert a.image.endswith("www_repertuar.jpg") and "Dla dzieci" in a.categories
    assert b.free is False and b.price == "40 zł" and b.address == "ul. Przykładowa 1, Rybnik"
    assert b.ticket_url == "https://bilety.example.pl/spektakl"


# --- Biblioteka --------------------------------------------------------------

def test_biblioteka_parser():
    items = json.loads(read("biblioteka_wydarzenie.json"))
    events = biblioteka.parse_events(items, {123: "Filia nr 2", 268: "Biblioteka Główna"}, {14: "Spotkania autorskie"}, NOW)
    assert len(events) == 2 + 6  # stare wydarzenie odfiltrowane, a cykl z harmonogramem rozbity na terminy
    first = events[0]
    second = next(e for e in events if e.venue == "Biblioteka Główna" and "Spotkania i literatura" in e.categories)
    assert first.venue == "Filia nr 2" and first.free is True and first.start.hour == 16
    assert second.venue == "Biblioteka Główna"


def test_biblioteka_cycle_with_schedule_is_split_into_dated_events():
    """Fixture odtworzony z widoku strony „Tu czytamy w styczniu” (31.12.2026): jedno wydarzenie z zakresem dat 7-30.01.2027,
    a terminy z godzinami są w punktach listy w opisie."""
    items = json.loads(read("biblioteka_wydarzenie.json"))
    events = biblioteka.parse_events(items, {123: "Filia nr 2", 268: "Biblioteka Główna"}, {14: "Spotkania autorskie"}, NOW)
    cycle = sorted((e for e in events if e.title.startswith("Tu Czytamy")), key=lambda e: e.start)
    assert [(e.start.day, e.start.hour, e.start.minute, e.title) for e in cycle] == [
        (7, 10, 0, "Tu Czytamy 0-2"), (7, 17, 0, "Tu Czytamy 3-6"), (11, 17, 0, "Tu Czytamy 0-2"),
        (14, 17, 0, "Tu Czytamy 3-6"), (30, 10, 0, "Tu Czytamy 3-6"), (30, 11, 30, "Tu Czytamy 6+"),
    ]
    assert all(e.start.year == 2027 and e.has_time and e.free is True and "Dla dzieci" in e.categories for e in cycle)
    assert "32 42 23 541 wew. 3" in cycle[0].description and "wypozyczalnia.dzieci@biblioteka.rybnik.pl" in cycle[0].description
    assert cycle[0].description.startswith("„Tu czytamy” to rodzinne warsztaty")  # zajawka pusta, więc pierwszy akapit opisu
    assert not any(e.title.startswith("Tu czytamy w styczniu") for e in events)  # wpis z zakresem dat zastąpiły terminy


def test_biblioteka_schedule_wraps_to_next_year_and_ignores_plain_lists():
    start = datetime(2026, 12, 20, tzinfo=TZ)
    html = "<ul><li><strong>28 grudnia</strong> 10.00 Warsztaty</li><li>5 stycznia godz. 11:30 – Ferie w bibliotece</li><li>Przynieś kapcie</li></ul>"
    assert biblioteka.parse_schedule(html, start) == [
        (datetime(2026, 12, 28, 10, 0, tzinfo=TZ), "Warsztaty"),
        (datetime(2027, 1, 5, 11, 30, tzinfo=TZ), "Ferie w bibliotece"),
    ]
    assert biblioteka.parse_schedule("<p>Bez listy</p>", start) == []


def _dateless(title, html, posted="2026-09-03T14:10:00"):
    return {"id": 9, "link": "https://www.biblioteka.rybnik.pl/wydarzenia/x/", "title": {"rendered": title}, "date": posted,
            "excerpt": {"rendered": ""}, "content": {"rendered": html}, "kategoria_wydarzenia": [],
            "meta_box": {"pimbp_event_date": "", "pimbp_event_hour": "", "pimbp_event_admission_type": ""}}


def test_biblioteka_event_with_empty_date_field_takes_the_date_from_the_text():
    """Seans „Tu Kino we wrześniu” miał puste pole daty, a termin tylko w tekście (odtworzone z opisu strony)."""
    now = datetime(2026, 9, 10, 9, 0, tzinfo=TZ)
    html = "<p>Zapraszamy na rodzinny seans w czwartek, 24 września, w godzinach 17:00–18:30. Wstęp wolny, obowiązują zapisy.</p>"
    (e,) = biblioteka.parse_events([_dateless("Tu Kino we wrześniu: „Pamiętniki Tatusia Muminka”", html)], {}, {}, now)
    assert (e.start, e.end, e.has_time) == (datetime(2026, 9, 24, 17, 0, tzinfo=TZ), datetime(2026, 9, 24, 18, 30, tzinfo=TZ), True)
    assert "Dla dzieci" in e.categories and e.venue == "Biblioteka"


def test_biblioteka_empty_date_field_does_not_invent_events():
    now = datetime(2026, 9, 18, 9, 0, tzinfo=TZ)
    # termin ruszenia zapisów to nie termin zajęć
    signup = "<p>Zapisy ruszają w poniedziałek, 21 września, o godz. 9:00.</p>"
    assert biblioteka.parse_events([_dateless("Tu czytamy – trwają zapisy", signup)], {}, {}, now) == []
    assert biblioteka.parse_events([_dateless("Ogłoszenie", "<p>Biblioteka zaprasza do czytania.</p>")], {}, {}, now) == []
    # przeszły termin jest odfiltrowany jak każdy inny
    past = "<p>Seans odbył się w czwartek, 3 września, o godz. 17:00.</p>"
    assert biblioteka.parse_events([_dateless("Tu Kino", past)], {}, {}, now) == []


def test_biblioteka_empty_date_field_with_schedule_list_and_year_wrap():
    now = datetime(2026, 12, 20, 9, 0, tzinfo=TZ)
    html = "<ul><li>5 stycznia 10.00 Tu Czytamy 0-2</li><li>12 stycznia 17.00 Tu Czytamy 3-6</li></ul>"
    events = biblioteka.parse_events([_dateless("Tu czytamy w styczniu", html, posted="2026-12-18T10:00:00")], {}, {}, now)
    assert [(e.start.year, e.start.month, e.start.day, e.title) for e in events] == [
        (2027, 1, 5, "Tu Czytamy 0-2"), (2027, 1, 12, "Tu Czytamy 3-6")]
    one = "<p>Seans w sobotę, 9 stycznia, o godz. 11.00.</p>"
    (e,) = biblioteka.parse_events([_dateless("Tu Kino w styczniu", one, posted="2026-12-18T10:00:00")], {}, {}, now)
    assert e.start == datetime(2027, 1, 9, 11, 0, tzinfo=TZ)


def test_tu_czytamy_and_tu_kino_are_children_events():
    from scraper.textutil import classify

    assert "Dla dzieci" in classify("Tu czytamy w styczniu – ruszyły zapisy!")
    assert "Dla dzieci" in classify("Styczniowy seans Tu Kino: „Basia cz. 3”")


# --- MOK Radlin --------------------------------------------------------------

def test_radlin_harmonogram():
    events = mok_radlin.parse_harmonogram(read("radlin_harmonogram.html"))
    assert len(events) == 4
    assert events[0].title.startswith("Kolędowanie z mok") and events[0].city == "Radlin"
    assert events[0].start == datetime(2027, 1, 6, 16, 30, tzinfo=TZ)
    assert events[0].url.endswith("szczegoly-10681.html")
    assert events[2].end == datetime(2027, 1, 18, 15, 0, tzinfo=TZ)
    assert events[3].start.date().isoformat() == "2027-01-18"  # wiersz bez daty dziedziczy poprzednią
    assert "Dla dzieci" in events[3].categories and "Kino" in events[3].categories


# --- Ręczne wpisy ------------------------------------------------------------

def test_manual_events_and_incomplete_rows_skipped():
    rows = [
        {"title": "Koncert w klubie", "start": "2027-01-15T20:00", "url": "https://facebook.com/events/1", "free": True},
        {"title": "Bez linku", "start": "2027-01-15T20:00"},
    ]
    events = manual.parse_manual(rows)
    assert len(events) == 1 and events[0].free is True and events[0].has_time


# --- Teksty ------------------------------------------------------------------

def test_detect_free():
    assert detect_free("Wstęp wolny!") is True
    assert detect_free("Wydarzenie bezpłatne, zapisy telefoniczne") is True
    assert detect_free("Bilety 35 zł") is False
    assert detect_free("Wstęp wolny dla dzieci, dorośli 20 zł") is None
    assert detect_free("Zapraszamy na koncert") is None


def test_classify_and_district():
    assert "Koncerty" in classify("Koncert Noworoczny")
    assert "Dla dzieci" in classify("Poranek z Zefirkiem")
    assert classify("Zebranie rady") == ["Inne"]
    assert "Koncerty" not in classify("Wycieczka do Chorzowa")  # „chor” nie łapie Chorzowa
    assert detect_district("Dom Kultury Niedobczyce") == "Niedobczyce"
    assert sentence_case("KONCERT NOWOROCZNY 2027") == "Koncert noworoczny 2027"
    assert sentence_case("Już Normalny Tytuł") == "Już Normalny Tytuł"


# --- Łączenie i .ics ---------------------------------------------------------

def test_merge_deduplicates_across_sources_and_keeps_best_fields():
    rybnik = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))
    city_ev = rybnik_eu.build_event(rybnik[3], None)  # Orkiestra Księżniczek, bez miejsca
    twin = rybnik_eu.build_event(rybnik[3], {"venue": "Teatr Ziemi Rybnickiej", "address": "Plac Teatralny 1", "description": "", "image": None, "ticket_url": None})
    twin.source = "manual"
    merged = pipeline.merge([city_ev, twin], {"rybnik_eu": 70, "manual": 90})
    assert len(merged) == 1
    ev = merged[0]
    assert ev["venue"] == "Teatr Ziemi Rybnickiej"
    assert {s["key"] for s in ev["sources"]} == {"rybnik_eu", "manual"}


def test_merge_keeps_different_showtimes_separate():
    items = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))
    e1 = rybnik_eu.build_event(items[0], None)
    e2 = rybnik_eu.build_event(items[0], None)
    e2.start = e2.start.replace(hour=20)
    assert len(pipeline.merge([e1, e2], {})) == 2


def test_ics_output():
    items = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))
    merged = pipeline.merge([rybnik_eu.build_event(i, None) for i in items], {})
    ics = pipeline.to_ics(merged, NOW)
    assert ics.startswith("BEGIN:VCALENDAR") and ics.count("BEGIN:VEVENT") == len(merged)
    assert "DTSTART:20270124T160000Z" in ics  # 17:00 w Warszawie = 16:00 UTC
    assert all(len(line.encode()) <= 75 for line in ics.split("\r\n"))


# --- Teatr Ziemi Rybnickiej ---------------------------------------------------

def test_teatr_ziemi_listing():
    evs = teatr_ziemi.parse_listing(read("teatr_wydarzenia.html"))
    by = {(e.title, e.start.isoformat()[:16]): e for e in evs}

    # trzy terminy jednego spektaklu = trzy wydarzenia
    sniezka = [e for e in evs if e.title.startswith("Królewna Śnieżka")]
    assert [e.start.hour for e in sniezka] == [13, 16, 19]
    assert sniezka[0].categories[0] == "Teatr i kabaret"
    assert sniezka[0].district == "Śródmieście" and sniezka[0].venue == "Teatr Ziemi Rybnickiej"

    # wystawa z zakresem dat, bez godziny końca
    wystawa = by[("Barbara Kowalczyk", "2026-12-09T17:30")]
    assert wystawa.end.date().isoformat() == "2027-01-03"
    assert wystawa.categories == ["Wystawy"] and wystawa.description.startswith("Granice percepcji")

    film = by[("Najlepsza owsianka na świecie", "2026-12-21T15:30")]
    assert film.categories == ["Kino"]

    # inne miejsce niż teatr
    kolenda = [e for e in evs if e.title.startswith("A z nami kolęda")][0]
    assert kolenda.venue == "Klub Kultury Harcówka" and kolenda.address == "Zakątek 19"
    assert "Koncerty" in kolenda.categories

    # plakietka "Nowy termin" trafia do opisu; karta bez daty i duplikat z karuzeli są pominięte
    assert by[("Rubinowe Gody", "2027-02-27T17:00")].description == "Nowy termin"
    assert not any(e.title == "Karta bez terminu" for e in evs)
    assert len([e for e in evs if e.title == "Barbara Kowalczyk"]) == 1
    assert len(evs) == 7


# --- iCal / Google Calendar ---------------------------------------------------

def test_ical_feed():
    evs = ical.parse_ics(
        read("kalendarz.ics").encode(), key="ical_bazalab", now=NOW,
        page_url="https://www.facebook.com/BazaLab.Rybnik", default_venue="Bazalab",
    )
    titles = [e.title for e in evs]
    assert "Stare wydarzenie" not in titles and "Odwołany koncert" not in titles

    plansz = next(e for e in evs if e.title == "Wieczór planszówek")
    assert plansz.start.isoformat() == "2027-01-15T18:30:00+01:00"
    assert plansz.end.isoformat() == "2027-01-15T22:00:00+01:00"
    assert plansz.venue == "Bazalab" and plansz.address == "ul. Przykładowa 1"  # miasto odcięte z adresu
    assert plansz.free is True and plansz.url == "https://www.facebook.com/events/123/"

    # całodniowe: koniec w iCal jest wyłączny, więc 20–23 stycznia to 20–22 stycznia
    cer = next(e for e in evs if e.title == "Warsztaty ceramiczne")
    assert cer.has_time is False and cer.end.date().isoformat() == "2027-01-22"
    assert cer.url == "https://example.com/ceramika"  # link z opisu, gdy brak pola URL

    # powtarzalne: trzy tygodnie, UTC przeliczone na czas lokalny
    jam = [e for e in evs if e.title == "Jam session"]
    assert [e.start.strftime("%m-%d %H:%M") for e in jam] == ["01-11 19:00", "01-18 19:00", "01-25 19:00"]
    assert jam[0].url == "https://www.facebook.com/BazaLab.Rybnik"  # brak URL: strona z konfiguracji


def test_ical_config(tmp_path):
    cfg = tmp_path / "ical.json"
    cfg.write_text(json.dumps([
        {"key": "Baza-Lab!", "label": "Bazalab", "ics": "https://example.com/a.ics", "venue": "Bazalab"},
        {"key": "zepsuty", "label": "Bez adresu"},
    ]), encoding="utf-8")
    srcs = ical.sources_from_config(cfg)
    assert [s.key for s in srcs] == ["ical_bazalab"] and srcs[0].venue == "Bazalab"


def test_ical_require_location_and_exclude():
    # w kalendarzu z Facebooka zaproszenia bez miejsca (np. urodziny znajomych) pomijamy
    evs = ical.parse_ics(read("kalendarz.ics").encode(), key="ical_facebook", now=NOW, require_location=True)
    assert [e.title for e in evs] == ["Wieczór planszówek"]
    evs = ical.parse_ics(read("kalendarz.ics").encode(), key="ical_facebook", now=NOW, exclude_regex=r"jam|ceramicz")
    assert sorted({e.title for e in evs}) == ["Wieczór planszówek"]


def test_ical_secret_url_from_env(tmp_path, monkeypatch):
    cfg = tmp_path / "ical.json"
    cfg.write_text(json.dumps([
        {"key": "facebook", "label": "Facebook", "ics_env": "FB_TEST_URL", "require_location": True},
    ]), encoding="utf-8")

    monkeypatch.delenv("FB_TEST_URL", raising=False)
    assert ical.sources_from_config(cfg) == []  # brak sekretu: źródło po cichu pomijane

    monkeypatch.setenv("FB_TEST_URL", "webcal://www.facebook.com/events/ical/upcoming/?uid=1&key=SEKRET")
    (src,) = ical.sources_from_config(cfg)
    assert src.key == "ical_facebook" and src.private and src.require_location
    assert src.ics_url.startswith("https://www.facebook.com/events/ical/upcoming/")  # webcal -> https
    assert "SEKRET" not in src.url  # adres ze strony źródła (stopka na stronie) nie zawiera klucza


def test_private_source_not_cached_or_leaked(tmp_path, monkeypatch):
    from scraper import run
    from scraper.sources.base import Source

    class Secret(Source):
        key, label, url, private = "tajne", "Tajne", "", True

        def fetch(self, now):
            raise RuntimeError("https://www.facebook.com/events/ical/upcoming/?uid=1&key=SEKRET")

    class Ok(Source):
        key, label, url = "ok", "Ok", "https://example.com"

        def fetch(self, now):
            return []

    monkeypatch.setattr(run, "all_sources", lambda: [Secret(), Ok()])
    monkeypatch.setattr(run, "all_course_sources", lambda: [])  # testy nie łączą się z internetem
    site = tmp_path / "site"
    assert run.main(["--data-dir", str(tmp_path / "data"), "--site-dir", str(site)]) == 0
    out = (site / "events.json").read_text(encoding="utf-8")
    assert "SEKRET" not in out
    assert not (tmp_path / "data" / "raw" / "tajne.json").exists()


# --- Galeria Sztuki Rzeczna ----------------------------------------------------

def test_galeria_program_posts():
    posts = json.loads(read("galeria_posts.json"))
    events = galeria_rzeczna.parse_program(posts)
    by_title = {e.title: e for e in events}
    assert "Ukugranie na dywanie (podstawy gry na ukulele)" not in " ".join(by_title)  # wydarzenie zamknięte
    assert len(events) == 6
    wernisaz = next(e for e in events if e.title.startswith("Wernisaż"))
    assert wernisaz.start.isoformat() == "2026-12-04T18:00:00+01:00"
    assert wernisaz.free is True
    assert "Wystawy" in wernisaz.categories
    sobota = by_title["Rodzinna sobota z architekturą"]
    assert sobota.price == "25 zł" and sobota.free is False
    assert "Dla dzieci" in sobota.categories
    assert by_title["Warsztat tworzenia biżuterii"].start.hour == 16
    assert by_title["Podróże po kulturze"].free is True
    assert all(e.venue == "Galeria Sztuki Rzeczna" and e.district == "Śródmieście" for e in events)


def test_galeria_cycle_dates_roll_over_year():
    posts = json.loads(read("galeria_posts.json"))
    events = galeria_rzeczna.parse_cycle(posts)
    starts = [e.start.strftime("%Y-%m-%d %H:%M") for e in events]
    assert starts == [
        "2026-12-19 11:30", "2027-01-09 11:30", "2027-01-23 11:30", "2027-02-13 11:30",
        "2027-03-13 11:30", "2027-04-17 11:30", "2027-05-15 11:30", "2027-06-19 11:30",
    ]
    assert events[0].title == "Rodzinne soboty w Rzecznej"
    assert events[0].ticket_url == "https://biletyna.pl/event/view/id/712484"
    assert events[0].price == "25 zł"


def test_galeria_exhibitions_only_current():
    html = read("galeria_wystawy.html")
    events = galeria_rzeczna.parse_exhibitions(html, NOW.date())
    assert [e.title for e in events] == ["Autoportret, portret", "Ślady pędzla, kreski światów – przerwany dialog"]
    first = events[0]
    assert first.start.date().isoformat() == "2026-10-09" and first.end.date().isoformat() == "2027-01-31"
    assert first.has_time is False and first.categories == ["Wystawy"]
    assert first.image.endswith("autoportret.jpg")
    assert events[1].start.date().isoformat() == "2026-12-04"  # początek bez roku → rok z końca zakresu


def test_galeria_program_wins_over_cycle_on_same_date():
    posts = json.loads(read("galeria_posts.json"))
    events = galeria_rzeczna.combine(galeria_rzeczna.parse_program(posts), galeria_rzeczna.parse_cycle(posts))
    at = [e.title for e in events if e.start.strftime("%Y-%m-%d %H:%M") == "2026-12-19 11:30"]
    assert at == ["Rodzinna sobota ze sztuką"]
    assert len(events) == 6 + 7  # program + 7 terminów cyklu bez 19.12


# --- Kopalnia Ignacy -----------------------------------------------------------

def test_kopalnia_sitemap_recent_events_only():
    items = kopalnia_ignacy.parse_sitemap(read("kopalnia_sitemap.xml"), NOW)
    assert [u.rsplit("/", 2)[-2] for u, _ in items] == [
        "szczodre-gody-spotkanie-astronomiczne-w-kopalni-ignacy",
        "ferie-na-ignacym-polkolonie-zimowe-2027",
    ]  # bez listy /wydarzenia/ i bez wydarzenia z 2021


def test_kopalnia_event_page():
    ev = kopalnia_ignacy.parse_event_page(read("kopalnia_event.html"), "https://www.kopalniaignacy.pl/wydarzenia/x/")
    assert ev.title == "Szczodre Gody. Spotkanie astronomiczne w Kopalni Ignacy."
    assert ev.start.isoformat() == "2026-12-19T17:30:00+01:00"  # pierwszy nagłówek, nie „Zobacz także”
    assert ev.venue == "Zabytkowa Kopalnia Ignacy" and ev.address == "ul. I. Mościckiego 3"
    assert ev.district == "Niewiadom"
    assert ev.price.startswith("10 zł") and ev.free is False
    assert ev.ticket_url == "https://bit.ly/szczodre-gody"
    assert ev.image.endswith("szczodre-gody.jpg")
    assert "Spotkania i literatura" in ev.categories


def _page(header, title="Test"):
    return f"<html><body><div>{header}</div><h1>{title}</h1></body></html>"


def test_kopalnia_header_variants():
    parse = lambda h: kopalnia_ignacy.parse_event_page(_page(h), "https://x/")  # noqa: E731
    r = parse("18-22.01.2027 / Półkolonie")
    assert (r.start.isoformat(), r.end.isoformat(), r.has_time) == ("2027-01-18T00:00:00+01:00", "2027-01-22T23:59:00+01:00", False)
    assert "Dla dzieci" in r.categories

    r = parse("06-08.11.2026 (PIĄTEK) GODZ. 9:00-15:00 (SOBOTA I NIEDZIELA) GODZ. 9:00-17:00 / Wystawa")
    assert (r.start.isoformat(), r.end.isoformat()) == ("2026-11-06T09:00:00+01:00", "2026-11-08T23:59:00+01:00")
    assert "Wystawy" in r.categories

    r = parse("26.11.2026 (CZWARTEK) GODZ. 15.30 - 18.30 / Rekreacja")
    assert (r.start.isoformat(), r.end.isoformat()) == ("2026-11-26T15:30:00+01:00", "2026-11-26T18:30:00+01:00")

    r = parse("06.12.2026 (NIEDZIELA) GODZ. 12:00-18:00 / Inne, Spotkanie")
    assert r.start.hour == 12 and r.end.hour == 18

    r = parse("28.12-02.01.2027 / Inne")
    assert (r.start.date().isoformat(), r.end.date().isoformat()) == ("2026-12-28", "2027-01-02")

    assert parse("Brak daty w nagłówku") is None


# --- Edukatorium Juliusz -------------------------------------------------------
# Fixtures odtworzone z widoku strony (nie surowy HTML): pierwsze uruchomienie w Actions sprawdzi prawdziwy układ.

def test_juliusz_list_keeps_only_dated_items():
    from scraper.sources import juliusz

    items = juliusz.parse_list(read("juliusz_list.html"))
    assert [i.title for i in items] == ["RYBNIK. MIASTO Z PIERNIKA", "LUDZKA DŁOŃ W MAŁYM PALCU"]  # „Pamięć Juliusza” bez daty pomijamy
    assert items[1].url == "https://www.juliusz.eu/ludzka-dlon-w-malym-palcu"
    assert "godz. od 9.00-13.00" in items[1].date_text
    assert juliusz.parse_list(read("juliusz_empty.html")) == []


def test_juliusz_date_variants():
    from scraper.sources import juliusz

    p = juliusz.parse_dates
    assert p("17.12.2026 – 10.01.2027") == ((2026, 12, 17), (2027, 1, 10))
    assert p("19-29.01.2027") == ((2027, 1, 19), (2027, 1, 29))
    assert p("28.12-02.01.2027") == ((2026, 12, 28), (2027, 1, 2))
    assert p("19.01.2027") == ((2027, 1, 19), (2027, 1, 19))
    assert p("31.02.2027") is None and p("„Juliusz” odzyskuje pamięć.") is None


def test_juliusz_detail_and_event():
    from scraper.sources import juliusz

    items = juliusz.parse_list(read("juliusz_list.html"))
    detail = juliusz.parse_detail(read("juliusz_detail.html"))
    assert detail["price"] == "25 zł" and detail["duration"] == "90 min"
    assert "6-12 lat" in detail["audience"] and "grupy zorganizowane" in detail["audience"]
    assert "797 356 147" in detail["signup"]
    assert "zainteresuje" not in detail["description"] and "25 zł" not in detail["description"]
    assert detail["image"].endswith("ludzka-dlon.jpg")

    ev = juliusz.build_event(items[1], detail)
    assert ev.title == "Ludzka dłoń w małym palcu"
    assert ev.start.isoformat() == "2027-01-19T09:00:00+01:00" and ev.end.isoformat() == "2027-01-29T13:00:00+01:00" and ev.has_time
    assert ev.venue == "Edukatorium Juliusz" and ev.address == "ul. Klasztorna 11" and ev.city == "Rybnik"
    assert ev.price == "25 zł" and ev.free is False
    assert "Dla dzieci" in ev.categories and "Warsztaty" in ev.categories
    assert ev.description.startswith("Dla: dzieci i młodzież w wieku 6-12 lat (grupy zorganizowane).")
    assert len(ev.description) <= 400


def test_juliusz_exhibition_is_a_date_range_without_time():
    from scraper.sources import juliusz

    item = juliusz.parse_list(read("juliusz_list.html"))[0]
    ev = juliusz.build_event(item)  # bez podstrony: same dane z listy
    assert ev.title == "Rybnik. Miasto z piernika"
    assert ev.start.isoformat() == "2026-12-17T00:00:00+01:00" and ev.end.isoformat() == "2027-01-10T23:59:00+01:00" and not ev.has_time
    assert ev.categories == ["Wystawy"]


# --- Gazeta Rybnicka, wiadomości (artykuły z zaproszeniami na wydarzenia) -------------------------------------
# Fixtures: tytuły i adresy z prawdziwego kanału i listy, treść artykułu odtworzona z jego opisu (nie dosłowna).

def test_rybnicka_news_rss_and_list_give_article_links():
    from scraper.sources import rybnicka_news as rn

    feed = rn.parse_rss(read("rybnicka_rss.xml"))
    assert [a.url.rsplit(":", 1)[-1] for a in feed] == ["4799", "4794", "4791", "4796"]  # wpis bez adresu artykułu odpada
    assert feed[1].published.isoformat() == "2026-12-16T11:41:47+01:00"
    lst = rn.parse_list(read("rybnicka_biznes.html"))
    assert [a.url.rsplit(":", 1)[-1] for a in lst] == ["4785", "4775", "4748"]  # numer strony ani obrazek bez tekstu nie są artykułami
    assert lst[0].title.startswith("Park Handlowy S1 w Rybniku zaprasza")


def test_rybnicka_news_event_from_sponsored_article():
    from datetime import date

    from scraper.sources import rybnicka_news as rn

    article = rn.parse_list(read("rybnicka_biznes.html"))[0]
    body = rn.parse_article(read("rybnicka_article_s1.html"))
    assert body["sponsored"] and len(body["paragraphs"]) == 3  # akapit poniżej 25 znaków odpada
    ev = rn.build_event(article, body, date(2026, 12, 18))
    assert ev.title == "Park Handlowy S1 w Rybniku zaprasza na event świąteczny 19 grudnia"
    assert ev.start.isoformat() == "2026-12-19T12:00:00+01:00" and ev.end.isoformat() == "2026-12-19T18:00:00+01:00" and ev.has_time
    assert (ev.venue, ev.address, ev.city, ev.source) == ("Park Handlowy S1", "ul. Żorska 2", "Rybnik", "rybnicka_news")
    assert ev.free is None  # „darmowa kawa” to nie wstęp wolny
    assert "Dla dzieci" in ev.categories and "sprawdź datę i godzinę" in ev.description and "sponsorowany" in ev.description
    assert rn.build_event(article, body, date(2026, 12, 20)) is None  # po wydarzeniu


def test_rybnicka_news_skips_non_events_covered_institutions_and_undated_articles():
    from datetime import date

    from scraper.sources import rybnicka_news as rn

    today = date(2026, 12, 19)
    para = ["Zapraszamy na spotkanie 19 grudnia o godz. 17:30 w sali parafialnej przy kościele."]
    ev = rn.build_event(rn.Article("Spotkanie opłatkowe", "https://www.rybnicka.eu/x/idn:1"), {"paragraphs": para}, today)
    assert ev.start.isoformat() == "2026-12-19T17:30:00+01:00" and ev.end is None and ev.free is None
    ignacy = rn.Article("Koncert w Kopalni Ignacy 19 grudnia", "https://www.rybnicka.eu/x/idn:2")
    assert rn.build_event(ignacy, {"paragraphs": para}, today) is None  # Ignacy ma własne źródło
    sesja = rn.Article("Sesja rady miasta zaprasza 19 grudnia", "https://www.rybnicka.eu/x/idn:3")
    assert rn.build_event(sesja, {"paragraphs": para}, today) is None
    undated = rn.Article("Mały magazyn zamiast dużej hali", "https://www.rybnicka.eu/x/idn:4")
    assert rn.build_event(undated, {"paragraphs": ["Self storage zyskuje na popularności wśród lokalnych firm w Rybniku."]}, today) is None
    past = rn.Article("Kiermasz świąteczny", "https://www.rybnicka.eu/x/idn:5")
    assert rn.build_event(past, {"paragraphs": ["Kiermasz odbył się 12 grudnia na rynku, a zapraszamy w przyszłym roku."]}, today) is None


def test_rybnicka_news_date_and_time_variants():
    from datetime import date

    from scraper.sources import rybnicka_news as rn

    t = date(2026, 12, 19)
    assert rn.find_dates("od 19 do 22 grudnia", t) == [(date(2026, 12, 19), date(2026, 12, 22))]
    assert rn.find_dates("28 grudnia – 2 stycznia", t) == [(date(2026, 12, 28), date(2027, 1, 2))]
    assert rn.find_dates("12 stycznia", t) == [(date(2027, 1, 12), date(2027, 1, 12))]  # styczeń po grudniu to następny rok
    assert rn.find_dates("10 grudnia", t) == [(date(2026, 12, 10), date(2026, 12, 10))]  # dopiero co minął, zostaje w przeszłości
    assert rn.find_dates("cena 12.50 zł", t) == []
    assert rn.find_times("w godz. 12-18") == ((12, 0), (18, 0))
    assert rn.find_times("19-22 grudnia") is None


# --- Focus Park (focuspark.pl) --------------------------------------------------

def test_focus_park_card_date_formats():
    from datetime import date

    from scraper.sources import focus_park as fp

    assert fp.parse_card_dates("20.12.2026 r.") == (date(2026, 12, 20), date(2026, 12, 20))
    assert fp.parse_card_dates("13-20.12.2026 r.") == (date(2026, 12, 13), date(2026, 12, 20))
    assert fp.parse_card_dates("19.12-20.12.2025 r.") == (date(2025, 12, 19), date(2025, 12, 20))
    assert fp.parse_card_dates("28.12-02.01.2027 r.") == (date(2026, 12, 28), date(2027, 1, 2))  # przełom roku
    assert fp.parse_card_dates("8-1.04.2022 r.") is None  # literówka na stronie: koniec przed początkiem
    assert fp.parse_card_dates("brak daty") is None


def test_focus_park_list_takes_title_and_date_from_each_card():
    from scraper.sources import focus_park as fp

    cards = fp.parse_list(read("focus_list.html"))
    assert len(cards) == 6  # wpis z /aktualnosci-rybniczanie/ nie jest wydarzeniem
    assert cards[1].title == "Prezenty & Kolędy..." and cards[1].date_text == "20.12.2026"
    assert cards[2].date_text == "13-20.12.2026"  # kafelki nie mieszają dat sąsiadów


def test_focus_park_event_gets_full_range_time_and_free_entry_from_detail_page():
    from datetime import date

    from scraper.sources import focus_park as fp

    card = fp.parse_list(read("focus_list.html"))[1]
    detail = fp.parse_detail(read("focus_detail.html"))
    assert detail["title"] == "Prezenty & Kolędy w Focus Park Rybnik"  # bez dopisku „- Focus Park”
    ev = fp.build_event(card, detail, date(2026, 12, 19))
    assert ev.start.isoformat() == "2026-12-18T00:00:00+01:00"  # na liście jest tylko 20.12, zakres 18-20 grudnia jest w treści
    assert ev.end.isoformat() == "2026-12-20T23:59:00+01:00" and not ev.has_time
    assert ev.free is True
    assert (ev.venue, ev.address, ev.district, ev.city, ev.source) == ("Focus Park Rybnik", "ul. Bolesława Chrobrego 1", "Śródmieście", "Rybnik", "focus_park")
    assert "o godz. 16:00" in ev.description and "tel." not in ev.description  # godzina koncertu zostaje, kontakt odpada
    assert ev.image.endswith("kiermasz.jpg")
    assert fp.build_event(card, detail, date(2026, 12, 21)) is None  # po wydarzeniu


def test_focus_park_skips_promotions_and_unfinished_cards():
    from datetime import date

    from scraper.sources import focus_park as fp

    today = date(2026, 12, 19)
    cards = fp.parse_list(read("focus_list.html"))
    promo = fp.parse_detail(read("focus_detail_promo.html"))
    assert fp.build_event(cards[0], promo, date(2026, 12, 14)) is None  # aplikacja i bilety do kina to reklama
    shopping = fp.Card("Święta & zakupy w Focus Park", "https://focuspark.pl/wydarzenia/x/", "13-20.12.2026")
    assert fp.build_event(shopping, {"paragraphs": ["Focus Park zaprasza na zakupy i atrakcje świąteczne."]}, today) is None
    # skrócony tytuł z listy bez strony wydarzenia: nie dodajemy ucinka, spróbujemy przy następnym przebiegu
    assert fp.build_event(cards[1], None, today) is None
    full = fp.Card("Mikołajki z Treflikami", "https://focuspark.pl/wydarzenia/y/", "20.12.2026")
    ev = fp.build_event(full, None, today)
    assert ev.title == "Mikołajki z Treflikami" and ev.start.date() == today.replace(day=20) and "Dla dzieci" in ev.categories


def test_focus_park_fetch_reads_list_then_detail_pages(monkeypatch):
    from scraper.sources import focus_park as fp

    pages = {
        fp.LIST_URL: read("focus_list.html"),
        "https://focuspark.pl/wydarzenia/prezenty-koledy-w-focus-park-rybnik/": read("focus_detail.html"),
        "https://focuspark.pl/wydarzenia/swieta-zakupy-w-focus-park/": read("focus_detail_promo.html"),
    }
    monkeypatch.setattr(fp.http, "get_text", lambda url, **kw: pages[url])
    events = fp.FocusPark().fetch(datetime(2026, 12, 19, 10, 0, tzinfo=TZ))
    assert [e.title for e in events] == ["Prezenty & Kolędy w Focus Park Rybnik"]


# --- klient HTTP -----------------------------------------------------------------

def test_http_client_sends_ascii_headers_to_a_real_server():
    """Pierwszy przebieg w GitHub Actions padł na polskim „ń” w User-Agent; testy na zapisanych stronach tego nie widziały."""
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from scraper import http

    USER_AGENT_SEEN = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            USER_AGENT_SEEN.append(self.headers.get("User-Agent"))
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("zażółć gęślą jaźń".encode("utf-8"))

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        old_pause, http.PAUSE = http.PAUSE, 0
        text = http.get_text(f"http://127.0.0.1:{server.server_port}/")
    finally:
        http.PAUSE = old_pause
        server.shutdown()
    assert text == "zażółć gęślą jaźń"  # odpowiedź z polskimi literami czytana poprawnie
    assert USER_AGENT_SEEN == [http.USER_AGENT]
    http.USER_AGENT.encode("ascii")
    for value in http.session().headers.values():
        str(value).encode("ascii")


def test_http_get_json_explains_a_non_json_answer():
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    import pytest

    from scraper import http

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html><title>Just a moment...</title></html>")

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    old_pause, http.PAUSE = http.PAUSE, 0
    try:
        with pytest.raises(RuntimeError) as err:
            http.get_json(f"http://127.0.0.1:{server.server_port}/json")
    finally:
        http.PAUSE = old_pause
        server.shutdown()
    assert "nie jest JSON-em" in str(err.value) and "HTTP 200" in str(err.value) and "Just a moment" in str(err.value)


def test_clean_drops_the_replacement_character_left_by_broken_emoji():
    from scraper.textutil import clean

    assert clean("dołącz do naszej rodziny! \ufffd Rybnicka Akademia") == "dołącz do naszej rodziny! Rybnicka Akademia"


def test_mok_zory_rows_are_read_by_the_date_in_the_title_attribute():
    """Fixture odtworzony z widoku strony (nie surowy HTML): data w atrybucie title, godzina bywa pominięta."""
    from datetime import date

    rows = mok_zory.parse_rows(read("zory_harmonogram.html"), date(2026, 12, 31))
    assert len(rows) == 13  # pasek wyboru dnia nie jest wierszem
    first, no_hour = rows[0], rows[1]
    assert (first.day, first.start, first.title) == (date(2026, 12, 31), (22, 0), "Sylwester z Teatrem Żelaznym")
    assert first.url == "https://mok.zory.pl/wydarzenie-3935-sylwester_z_teatrem_zelaznym-szczegoly-782611.html"
    assert no_hour.start is None and no_hour.title == "STUDIUM RYSUNKU I MALARSTWA"
    assert next(r for r in rows if "JOGA" in r.title).end == (19, 0)


def test_mok_zory_splits_one_off_events_from_weekly_classes():
    from datetime import date

    rows = mok_zory.parse_rows(read("zory_harmonogram.html"), date(2026, 12, 31))
    events, classes = mok_zory.split_rows(rows)
    titles = {mok_zory.build_event(r).title for r in events}
    assert "Noworoczna Gala z szampanem" in titles and "Sylwester z Teatrem Żelaznym" in titles
    assert "Koncert noworoczny" in titles  # powtarza się 3 razy, ale koncert nie jest zajęciami
    assert not any("Joga" in t or "Sari" in t for t in titles)
    assert len(classes) == 2  # joga i SARI


def test_mok_zory_course_only_for_kids_with_weekday_and_time():
    from datetime import date

    rows = mok_zory.parse_rows(read("zory_harmonogram.html"), date(2026, 12, 31))
    _, classes = mok_zory.split_rows(rows)
    courses = [c for c in (mok_zory.build_course(g) for g in classes.values()) if c]
    assert [c.title for c in courses] == ["Zespół Pieśni i Tańca SARI – zajęcia dla dzieci i młodzieży"]  # joga dla dorosłych pominięta
    c = courses[0]
    assert c.city == "Żory" and c.schedule == [{"day": 4, "start": "17:30", "end": None, "note": None}]  # piątek


def test_mok_zory_ignores_pager_row_and_kind_cell_is_not_a_venue():
    from datetime import date

    html = """<table>
    <tr onclick="javascript:location.href=('/wydarzenie-3945-potem_i_hrabi_na_bis-szczegoly-783099.html')">
      <td><span title="06-01-2027"></span></td><td>16:00</td><td>Potem i Hrabi na bis</td><td>Spektakl</td></tr>
    <tr onclick="javascript:location.href=('/wydarzenie-3945-potem_i_hrabi_na_bis-szczegoly-783099.html')">
      <td><span title="06-01-2027"></span></td><td>16:00</td><td>Potem i Hrabi na bis</td></tr>
    <tr><td>1 2 3 4 5 Liczba wydarzeń: 1483</td><td>Następna strona ostatnia strona</td></tr></table>"""
    rows = mok_zory.parse_rows(html, date(2026, 12, 31))
    assert len(rows) == 1
    assert rows[0].place is None
    assert mok_zory.build_event(rows[0]).venue == "Miejski Ośrodek Kultury w Żorach"


def test_rybnicka_news_takes_time_from_the_sentence_with_the_first_date():
    from datetime import date

    from scraper.sources import rybnicka_news as rn

    para = [
        "Przed nami świąteczno-noworoczne koncerty w rybnickich kościołach z udziałem orkiestry i gości.",
        "Pierwszy koncert zaplanowano na niedzielę 3 stycznia, po mszy o 17.00 w kościele w Niedobczycach.",
        "Drugi koncert odbędzie się 6 stycznia po mszy o 16.00 w Rybnickiej Kuźni.",
    ]
    art = rn.Article("Koncerty z orkiestrą dętą", "https://www.rybnicka.eu/x/idn:4806")
    ev = rn.build_event(art, {"title": "Koncerty z orkiestrą dętą", "paragraphs": para}, date(2026, 12, 31))
    assert ev is not None
    assert (ev.start.day, ev.start.hour, ev.start.minute, ev.has_time) == (3, 17, 0, True)

    # godzina z następnego terminu nie może przejść na pierwszy, który jej nie ma
    para2 = ["Zapraszamy na koncert w niedzielę 3 stycznia. Kolejny odbędzie się 6 stycznia o 16.00."]
    ev2 = rn.build_event(art, {"title": "Koncerty z orkiestrą dętą", "paragraphs": para2}, date(2026, 12, 31))
    assert ev2 is not None and ev2.has_time is False


def test_start_times_are_read_from_text_but_not_from_opening_hours_prices_or_dates():
    from scraper.textutil import find_start_times as f

    assert f("Godz. 15.00-16.00 dla maluchów. Godz. 16:30 dla starszych.") == [((15, 0), (16, 0)), ((16, 30), None)]
    assert f("Koncert po mszy o 17.00 w kościele") == [((17, 0), None)]
    assert f("Początek o 19:30, wstęp wolny") == [((19, 30), None)]
    assert f("Warsztaty 18:00–20:00") == [((18, 0), (20, 0))]
    assert f("Galeria czynna wt–czw 9–17, od godz. 10") == []
    assert f("Kasa czynna od godz. 16, zapisy od godz. 8.00") == []
    assert f("Wystawa 10.01-12.01, bilet 17.00 zł, spotkanie o 6.10") == []


def test_pipeline_fills_missing_time_from_description_only_for_single_day_events():
    from datetime import datetime

    from scraper.model import TZ, Event
    from scraper.pipeline import fill_time

    day = datetime(2027, 2, 6, tzinfo=TZ)
    ev = Event(title="Karnawał dla dzieci", start=day, source="dk_chwalowice", url="u", has_time=False,
               description="Godz. 15.00-16.00 - dla dzieci 2-4 lat. Godz. 16:30 - dla dzieci 5-8 lat.")
    out = fill_time(ev)
    assert out.has_time and (out.start.hour, out.start.minute) == (15, 0) and out.end is None  # kilka grup: najwcześniejsza godzina

    single = fill_time(Event(title="Spotkanie", start=day, source="x", url="u", has_time=False, description="Zaczynamy o 18.30."))
    assert (single.start.hour, single.start.minute, single.has_time) == (18, 30, True)

    exhibition = Event(title="Wystawa", start=day, end=datetime(2027, 3, 6, 23, 59, tzinfo=TZ), source="x", url="u",
                       has_time=False, description="Wernisaż o 18.00, galeria czynna do 19.00.")
    assert fill_time(exhibition).has_time is False  # wystawa wielodniowa nie ma jednej godziny
    already = Event(title="Koncert", start=day.replace(hour=20), source="x", url="u", description="Początek o 19:00")
    assert fill_time(already).start.hour == 20  # godzina z pola ma pierwszeństwo


# --- artykuł o cyklu koncertów: osobne wydarzenia z kościołami i łączenie z kalendarzem miasta -----------------

CYCLE_PARAGRAPHS = [
    "Przed nami świąteczno-noworoczne koncerty w rybnickich kościołach z udziałem orkiestry i zaproszonych gości.",
    "Pierwszy z koncertów zaplanowano na niedzielę 3 stycznia, po mszy, która rozpocznie się o 17.00 "
    "w kościele Najświętszego Serca Pana Jezusa w Niedobczycach.",
    "Solista zaśpiewa też podczas koncertu 31 stycznia (po mszy o 15.00) w kościele św. Brata Alberta w Kamieniu.",
    "Wokalistka wystąpi 6 stycznia w Kościele Wniebowzięcia NMP w Rybnickiej Kuźni (po mszy o 16.00) "
    "oraz 17 stycznia Kościele Rzymskokatolickim pw. Świętej Trójcy w Popielowie (po mszy o 17.00).",
    "Kolędy zabrzmią 24 stycznia o 16.00 w kościele św. Barbary w Boguszowicach Osiedlu, a następnie "
    "31 stycznia o 11.30 w kościele w Kłokocinie. Zapraszamy!",
]


def _cycle_events():
    from datetime import date

    from scraper.sources import rybnicka_news

    article = rybnicka_news.Article("Gwiazdy z orkiestrą w rybnickich kościołach", "https://www.rybnicka.eu/x/idn:1")
    return rybnicka_news.build_events(article, {"title": article.title, "paragraphs": CYCLE_PARAGRAPHS}, date(2027, 1, 1))


def test_rybnicka_news_article_with_many_dates_gives_one_event_per_church():
    events = _cycle_events()
    got = {(e.start.strftime("%d.%m %H:%M"), e.venue) for e in events}
    assert got == {
        ("03.01 17:00", "Kościół Najświętszego Serca Pana Jezusa w Niedobczycach"),
        ("31.01 15:00", "Kościół św. Brata Alberta w Kamieniu"),
        ("06.01 16:00", "Kościół Wniebowzięcia NMP w Rybnickiej Kuźni"),
        ("17.01 17:00", "Kościół pw. Świętej Trójcy w Popielowie"),
        ("24.01 16:00", "Kościół św. Barbary w Boguszowicach Osiedlu"),
        ("31.01 11:30", "Kościół w Kłokocinie"),
    }
    assert all(e.has_time and e.title.startswith("Koncert noworoczny – ") for e in events)
    assert {e.district for e in events} == {"Niedobczyce", "Kamień", "Rybnicka Kuźnia", "Popielów", "Boguszowice", "Kłokocin"}


def test_rybnicka_news_article_with_one_date_stays_single_event():
    from datetime import date

    from scraper.sources import rybnicka_news

    article = rybnicka_news.Article("Kiermasz świąteczny w Parku S1", "https://www.rybnicka.eu/x/idn:2")
    body = {"title": article.title, "paragraphs": ["Zapraszamy na kiermasz 19 grudnia od godz. 10 do 18 w Parku Handlowym S1."]}
    events = rybnicka_news.build_events(article, body, date(2026, 12, 18))
    assert len(events) == 1 and events[0].title == "Kiermasz świąteczny w Parku S1"


def _plain(title, start, venue=None, source="rybnik_eu", city="Rybnik"):
    from scraper.model import Event

    return Event(title=title, start=start, end=None, has_time=True, source=source, url="https://example.com/" + title[:8],
                 venue=venue, address=None, district=None, city=city, categories=["Koncerty"], free=None, price=None,
                 image=None, description="", ticket_url=None)


def test_merge_joins_city_cycle_entry_with_specific_concert_and_church_from_article():
    at = datetime(2027, 1, 24, 16, 0, tzinfo=TZ)
    generic = _plain("Koncerty noworoczne w rybnickich kościołach", at)
    specific = _plain("Koncert Noworoczny w Parafii św. Barbary w Boguszowicach Osiedlu", at)
    article = _plain("Koncert noworoczny – Kościół św. Barbary w Boguszowicach Osiedlu", at, "Kościół św. Barbary w Boguszowicach Osiedlu", "rybnicka_news")
    other_time = _plain("Koncerty noworoczne w rybnickich kościołach", datetime(2027, 1, 17, 17, 0, tzinfo=TZ))
    merged = pipeline.merge([generic, specific, article, other_time], {"rybnik_eu": 70, "rybnicka_news": 20})
    assert len(merged) == 2
    one = next(m for m in merged if m["start"].startswith("2027-01-24"))
    assert one["venue"] == "Kościół św. Barbary w Boguszowicach Osiedlu"
    assert "Boguszowicach" in one["title"] and len(one["sources"]) == 3


def test_merge_keeps_different_concerts_at_the_same_time_apart():
    at = datetime(2027, 1, 24, 17, 0, tzinfo=TZ)
    a = _plain("Leszek Możdżer Solo", at, "Teatr Ziemi Rybnickiej")
    b = _plain("Koncert noworoczny – Kościół w Kłokocinie", at, "Kościół w Kłokocinie", "rybnicka_news")
    c = _plain("Warsztaty ceramiczne dla dorosłych", at)
    d = _plain("Warsztaty origami dla dzieci", at, "Biblioteka")
    e = _plain("Koncert noworoczny w Parafii św. Anny", at, "Kościół św. Anny")
    assert len(pipeline.merge([a, b, c, d, e], {})) == 5


def test_rybnicka_news_year_for_dates_around_new_year():
    from datetime import date

    from scraper.sources.rybnicka_news import _year_for, find_dates

    assert _year_for(12, 18, date(2027, 1, 1)) == 2026  # święta sprzed dwóch tygodni, nie grudzień za rok
    assert _year_for(1, 3, date(2026, 12, 29)) == 2027
    assert _year_for(1, 5, date(2027, 1, 10)) == 2027
    assert _year_for(3, 1, date(2026, 12, 20)) == 2027
    assert find_dates("Kiermasz 18 grudnia", date(2027, 1, 1)) == [(date(2026, 12, 18), date(2026, 12, 18))]
