"""Czytnik harmonogramu ActiveNow i automatyczne uzupełnianie wpisów z data/courses.json."""
import json
from datetime import date, datetime
from pathlib import Path

from scraper import activenow, render_fetch
from scraper.model import TZ
from scraper.sources import manual_courses

FIX = Path(__file__).parent / "fixtures" / "lionki_rendered.txt"
ROWS = json.loads((Path(__file__).parents[1] / "data" / "courses.json").read_text(encoding="utf-8"))
TODAY = date(2026, 12, 19)


def text() -> str:
    return FIX.read_text(encoding="utf-8")


def lionki(rows):
    return {r["title"]: r for r in rows if r["provider"].startswith("Lionki")}


def test_parses_every_group_on_the_page():
    groups = activenow.parse_groups(text())
    assert len(groups) == 28
    assert {g.day for g in groups} == {0, 1, 2, 3, 4}
    kinds = {k: sum(1 for g in groups if g.kind == k) for k in ("ogolne", "od3lat", "maluchy", "simby")}
    assert kinds == {"ogolne": 22, "od3lat": 3, "maluchy": 1, "simby": 2}
    last = groups[-1]
    assert (last.day, last.start, last.end, last.lessons) == (4, "17:10", "18:00", 10)
    assert (last.date_from, last.date_to) == (date(2027, 1, 8), date(2027, 4, 2))
    running = next(g for g in groups if g.day == 0 and g.start == "17:10")
    assert running.in_progress and running.date_from == date(2026, 12, 14) and running.lessons is None


def test_venue_from_sentence_and_fallback():
    assert activenow.parse_venues(text()) == {0: "elektrownia", 2: "elektrownia", 3: "elektrownia", 1: "boguszowice", 4: "boguszowice"}
    swapped = "Basen Boguszowice – poniedziałki. Basen Elektrownia – wtorki i piątki."
    v = activenow.parse_venues(swapped)
    assert v[0] == "boguszowice" and v[1] == "elektrownia" and v[4] == "elektrownia"
    assert activenow.parse_venues("brak zdania")[2] == "elektrownia"  # tabela awaryjna


def test_garbage_text_has_no_groups():
    assert activenow.parse_groups("") == []
    assert activenow.parse_groups("Zapisy trwają!\n16:00 – 16:30\nzajęcia") == []
    assert activenow.parse_groups("16:00 – 16:30\nponiedziałki") == []  # godzina bez nazwy to nie grupa
    cut = activenow.parse_groups("16:00 – 16:30\nponiedziałki\nDUŻY BASEN")  # urwany wiersz nie może zawiesić parsera
    assert len(cut) == 1 and cut[0].date_from is None and cut[0].lessons is None


def test_year_of_start_date_taken_from_end_date():
    g = next(g for g in activenow.parse_groups(text()) if g.day == 1)
    assert (g.date_from, g.date_to) == (date(2027, 1, 5), date(2027, 3, 23))
    assert activenow._dates("30.11 – 15.01.2027") == (date(2026, 11, 30), date(2027, 1, 15))


def test_schedule_merges_parallel_groups_but_not_successive_courses():
    groups = [g for g in activenow.parse_groups(text()) if g.day in (2, 4)]
    wed = {(s["start"], s["end"]): s["note"] for s in activenow.to_schedule([g for g in groups if g.day == 2])}
    assert wed[("17:00", "17:50")] == "duży basen, 2 grupy"
    assert wed[("16:00", "16:45")] == "duży basen" and wed[("16:00", "16:50")] == "duży basen"
    fri = [s for s in activenow.to_schedule([g for g in groups if g.day == 4 and g.kind == "ogolne"])]
    assert [(s["start"], s["note"]) for s in fri] == [("16:10", "duży basen"), ("17:10", "duży basen")]  # 2 kursy po kolei, nie 2 grupy naraz


def test_terms_description():
    mon = [g for g in activenow.parse_groups(text()) if g.day == 0 and g.kind == "ogolne"]
    assert activenow.describe_terms(mon) == "pn 14.12.2026–08.03.2027 (w trakcie)"


def test_apply_auto_fills_all_six_swimming_entries():
    out = lionki(manual_courses.apply_auto(ROWS, {"lionki": text()}, TODAY))
    assert len(out) == 6
    elek = out["Nauka pływania: Lionki, Elektrownia Rybnik"]
    assert {s["day"] for s in elek["schedule"]} == {"pn", "śr", "cz"}
    assert ("pn", "17:10", "18:00") in {(s["day"], s["start"], s["end"]) for s in elek["schedule"]}
    assert elek["description"].startswith("Terminy kursów: pn 14.12.2026")
    simby = out["Pływanie niemowląt Simby: Lionki, Elektrownia Rybnik"]
    assert [(s["day"], s["start"]) for s in simby["schedule"]] == [("cz", "15:00"), ("cz", "15:30")]
    akw = out["Pływanie od 3 lat, mały basen: Lionki, pływalnia Akwarium"]
    assert {s["day"] for s in akw["schedule"]} == {"wt", "pt"}
    assert all("lista rezerwowa" in r["note"] for r in out.values())


def test_apply_auto_note_mentions_stamp_only_when_known():
    stamped = lionki(manual_courses.apply_auto(ROWS, {"lionki": "# pobrano: 2026-12-20T04:17+01:00\n" + text()}, TODAY))
    assert all("(stan z 20.12.2026)" in r["note"] for r in stamped.values())
    plain = lionki(manual_courses.apply_auto(ROWS, {"lionki": text()}, TODAY))
    assert all("(stan z" not in r["note"] for r in plain.values())


def test_apply_auto_keeps_manual_data_when_text_is_missing_broken_or_stale():
    original = lionki(ROWS)
    for texts, today in (({}, TODAY), ({"lionki": "Strona z błędem 503"}, TODAY), ({"lionki": text()}, date(2027, 6, 1))):
        out = lionki(manual_courses.apply_auto(ROWS, texts, today))
        assert out == original


def test_apply_auto_hides_entry_without_current_groups():
    groups = [g for g in activenow.parse_groups(text()) if g.kind != "simby"]  # harmonogram bez grup Simby
    assert len(groups) == 26
    only_big = "\n".join(
        f"{g.start} – {g.end}\n{['poniedziałki','wtorki','środy','czwartki','piątki'][g.day]}\n{g.label}\n{g.date_from:%d.%m.%Y} – {g.date_to:%d.%m.%Y}\n10 lekcji" for g in groups
    )
    out = lionki(manual_courses.apply_auto(ROWS, {"lionki": only_big}, TODAY))
    assert "Pływanie niemowląt Simby: Lionki, Elektrownia Rybnik" not in out
    assert len(out) == 5


def test_rows_without_auto_pass_through_untouched():
    plain = [r for r in ROWS if not r.get("auto")]
    assert manual_courses.apply_auto(plain, {"lionki": text()}, TODAY) == plain


def test_manual_courses_source_reads_rendered_file(tmp_path, monkeypatch):
    (tmp_path / "lionki.txt").write_text(text(), encoding="utf-8")
    monkeypatch.setattr(manual_courses, "RENDERED_DIR", tmp_path)
    courses = [c for c in manual_courses.ManualCourses().fetch_courses(datetime(2026, 12, 19, 12, tzinfo=TZ)) if c.provider.startswith("Lionki")]
    assert len(courses) == 6
    assert all(c.schedule and all(s["start"] and s["end"] for s in c.schedule) for c in courses)


# --- pobieranie przeglądarką -------------------------------------------------------------------

CFG = {"key": "lionki", "url": "https://example.test/", "wait": "x", "parser": "activenow"}
NOW = datetime(2026, 12, 19, 12, 0, tzinfo=TZ)


def test_refresh_saves_valid_page_with_header(tmp_path):
    assert render_fetch.refresh(CFG, tmp_path, NOW, fetcher=lambda url, wait: text()) == "ok"
    saved = (tmp_path / "lionki.txt").read_text(encoding="utf-8")
    assert saved.startswith("# pobrano: 2026-12-19T12:00+01:00\n")
    assert len(activenow.parse_groups(saved)) == 28  # nagłówek nie psuje parsera


def test_refresh_keeps_last_good_data_on_bad_page_or_error(tmp_path):
    (tmp_path / "lionki.txt").write_text("# pobrano: 2026-12-01T10:00+01:00\nstare dane", encoding="utf-8")
    assert render_fetch.refresh(CFG, tmp_path, NOW, fetcher=lambda url, wait: "Strona w przebudowie") == "odrzucone"

    def boom(url, wait):
        raise TimeoutError("nie ładuje się")

    assert render_fetch.refresh(CFG, tmp_path, NOW, fetcher=boom) == "blad"
    assert "stare dane" in (tmp_path / "lionki.txt").read_text(encoding="utf-8")


def test_refresh_skips_recent_download_unless_forced(tmp_path):
    calls = []

    def fetcher(url, wait):
        calls.append(url)
        return text()

    assert render_fetch.refresh(CFG, tmp_path, NOW, fetcher=fetcher) == "ok"
    assert render_fetch.refresh(CFG, tmp_path, datetime(2026, 12, 19, 20, 0, tzinfo=TZ), fetcher=fetcher) == "swieze"
    assert render_fetch.refresh(CFG, tmp_path, datetime(2026, 12, 20, 12, 1, tzinfo=TZ), fetcher=fetcher) == "ok"  # po ponad 20 godzinach
    assert render_fetch.refresh(CFG, tmp_path, datetime(2026, 12, 20, 12, 2, tzinfo=TZ), force=True, fetcher=fetcher) == "ok"
    assert len(calls) == 3


def test_freshness_needs_a_readable_header():
    assert not render_fetch.is_fresh(None, NOW)
    assert not render_fetch.is_fresh("brak nagłówka", NOW)
    assert not render_fetch.is_fresh("# pobrano: wczoraj\n", NOW)


def test_rendered_pages_config_is_valid():
    cfg = json.loads((Path(__file__).parents[1] / "data" / "rendered_pages.json").read_text(encoding="utf-8"))
    assert cfg and all(c["url"].startswith("https://") and c["parser"] in render_fetch.PARSERS and c["key"] for c in cfg)
    keys = {r["auto"]["source"] for r in ROWS if r.get("auto")}
    assert keys <= {c["key"] for c in cfg}  # każdy automatyczny wpis ma stronę do pobrania
    for c in cfg:
        if c.get("filter"):
            assert c["filter"]["button"] and c["filter"]["options"]
            places = {r["auto"]["place"] for r in ROWS if r.get("auto", {}).get("source") == c["key"]}
            assert places <= set(c["filter"]["options"])  # wpis z miejscem, którego filtr nie pobiera, nigdy by się nie zaktualizował


# --- drugi układ widżetu: szkoła Misiek (bez dat kursów, karty pod nagłówkami dni, kursy 2x w tygodniu) ---------------

MISIEK = Path(__file__).parent / "fixtures" / "misiek_rendered.txt"


def test_misiek_layout_has_no_duplicates_and_keeps_every_day():
    groups = activenow.parse_groups(MISIEK.read_text(encoding="utf-8"))
    assert len(groups) == 12  # 12 terminów w tygodniu, mimo że karty 2x w tygodniu stoją pod dwoma nagłówkami
    kinds = {k: sum(1 for g in groups if g.kind == k) for k in ("podstawowa", "doskonalenie", "sekcja")}
    assert kinds == {"podstawowa": 6, "doskonalenie": 2, "sekcja": 4}
    assert all(g.date_from is None and g.lessons is None for g in groups)
    basic = activenow.to_schedule([g for g in groups if g.kind == "podstawowa"])
    assert [(s["day"], s["start"], s["end"]) for s in basic] == [(0, "18:00", "18:45"), (1, "18:00", "18:45"), (2, "19:00", "19:45"), (4, "18:00", "18:45"), (5, "12:00", "12:45"), (6, "11:00", "11:45")]
    assert basic[0]["note"] == "GR.1, nauka podstawowa, 2x w tygodniu" and basic[4]["note"] == "GR.3, nauka podstawowa, 2x w weekend"


def test_apply_auto_fills_misiek_entries_without_pool_filter():
    out = {r["title"]: r for r in manual_courses.apply_auto(ROWS, {"misiek": MISIEK.read_text(encoding="utf-8")}, TODAY) if r["provider"].startswith("Szkoła Pływania Misiek")}
    assert len(out) == 3
    basic = out["Nauka pływania od 6 lat, poziom podstawowy: Szkoła Pływania Misiek"]
    assert {s["day"] for s in basic["schedule"]} == {"pn", "wt", "śr", "pt", "sb", "nd"}
    assert not basic["description"].startswith("Terminy kursów")  # widżet nie podaje dat kursów
    assert "lista rezerwowa" not in basic["note"]
    sekcja = out["Amatorska sekcja pływacka: Szkoła Pływania Misiek"]
    assert {s["day"] for s in sekcja["schedule"]} == {"wt", "cz", "sb", "nd"} and not sekcja.get("age")


def test_misiek_age_price_and_source_are_set():
    rows = {r["title"]: r for r in ROWS if r["provider"].startswith("Szkoła Pływania Misiek")}
    kids = rows["Nauka pływania od 6 lat, poziom podstawowy: Szkoła Pływania Misiek"]
    assert kids["age"] == "od 6 lat" and kids["price"].startswith("43 zł")
    assert all(r["auto"]["source"] == "misiek" for r in rows.values())


# --- trzeci układ: Duda Sport (osobna strona zapisów, filtr „Miejsce”, ceny w kartach) ---------------------------------

DUDA = Path(__file__).parent / "fixtures" / "duda_rendered.txt"


def duda_groups():
    return activenow.parse_groups(DUDA.read_text(encoding="utf-8"))


def test_duda_groups_are_split_by_place_without_duplicates():
    text = DUDA.read_text(encoding="utf-8")
    assert activenow.places_in(text) == {"Rybnik Boguszowice", "Rybnik Elektrownia", "Rybnik Yntka"}
    by_place: dict[str, int] = {}
    for g in duda_groups():
        by_place[g.place] = by_place.get(g.place, 0) + 1
    # Żabki (wtorki, czwartki) to dwa terminy tygodnia, ale jeden kurs: 9 kursów na Yntce = 10 terminów
    assert by_place == {"Rybnik Boguszowice": 2, "Rybnik Elektrownia": 6, "Rybnik Yntka": 10}


def test_duda_prices_dates_and_kinds():
    groups = duda_groups()
    zabki = [g for g in groups if "abki" in g.label]
    assert {g.day for g in zabki} == {1, 3} and zabki[0].price == "420 zł za miesiąc (grudzień 2026), 240 zł za miesiąc (styczeń 2027)"
    fri = [g for g in groups if g.place == "Rybnik Elektrownia"]
    assert {g.price for g in fri} == {"540 zł za całość"} and fri[0].date_from == date(2026, 11, 20) and fri[0].date_to == date(2027, 2, 26)
    adult = [g for g in groups if g.kind == "dorosli"]
    assert len(adult) == 1 and adult[0].price == "1 000 zł za całość"  # „DOROSLI … doskonalenie” to nie zwykłe doskonalenie
    assert {g.kind for g in groups if "DOSKONALENIE" in g.label.upper() and g.kind != "dorosli"} == {"doskonalenie"}


def test_summarize_price_puts_lowest_first():
    yntka = [g for g in duda_groups() if g.place == "Rybnik Yntka" and g.kind == "doskonalenie"]
    assert activenow.summarize_price(yntka) == "900 zł za całość (w innych grupach do 950 zł)"
    assert activenow.summarize_price([g for g in duda_groups() if g.place == "Rybnik Boguszowice"]) == "900 zł za całość"
    assert activenow.summarize_price([]) is None


def duda_filled():
    rows = [r for r in ROWS if r.get("auto", {}).get("source") == "duda"]
    return rows, {r["title"]: r for r in manual_courses.apply_auto(rows, {"duda": DUDA.read_text(encoding="utf-8")}, TODAY)}


def test_apply_auto_fills_every_duda_entry_and_leaves_no_group_unclaimed():
    rows, out = duda_filled()
    assert len(rows) == 10 and len(out) == 10
    report: list[str] = []
    manual_courses.apply_auto(ROWS, {"duda": DUDA.read_text(encoding="utf-8"), "lionki": text(), "misiek": MISIEK.read_text(encoding="utf-8")}, TODAY, report)
    assert report == []  # każda grupa z harmonogramu ma swój wpis w courses.json
    elek = out["Pływanie dzieci 3,5–5 lat: Duda Sport, Elektrownia"]
    assert [(s["day"], s["start"], s["note"]) for s in elek["schedule"]] == [("pt", "17:30", "z rodzicem w wodzie"), ("pt", "18:00", "bez rodzica w wodzie")]
    assert elek["price"] == "540 zł za całość" and elek["description"].startswith("Terminy kursów: pt 20.11.2026–26.02.2027 (w trakcie)")
    assert "Cena z systemu zapisów" in elek["note"]
    zabki = out["Akademia pływania Żabki 5–8 lat: Duda Sport, Yntka"]
    assert [s["day"] for s in zabki["schedule"]] == ["wt", "cz"] and zabki["price"].startswith("420 zł za miesiąc")


def test_new_duda_group_is_reported_and_missing_place_keeps_manual_entry():
    rows, _ = duda_filled()
    text = DUDA.read_text(encoding="utf-8")
    extra = text.replace("SOBOTA\n", "SOBOTA\nPływanie\n08:00 – 08:45\nsoboty\nSobota 8.00 nowa grupa\nZAPISZ SIĘ\n12.09.2026 – 17.01.2027 (w trakcie)\nPozostały 3 lekcje\n800 zł za całość\n", 1)
    report: list[str] = []
    manual_courses.apply_auto(rows, {"duda": extra}, TODAY, report)
    assert report == ["duda: grupa bez wpisu w data/courses.json: Rybnik Yntka, sb 08:00–08:45 Sobota 8.00 nowa grupa"]
    # tekst bez sekcji miejsc (np. zmieniony układ strony): wpisy zostają takie, jak wpisano je ręcznie
    flat = "\n".join(ln for ln in text.splitlines() if not ln.startswith("==="))
    assert manual_courses.apply_auto(rows, {"duda": flat}, TODAY) == rows


def test_duda_entry_disappears_when_its_group_is_gone_from_fresh_schedule():
    rows, _ = duda_filled()
    text = DUDA.read_text(encoding="utf-8").replace("Piątek 18.00 nauka pływania", "Piątek 18.00 inne zajęcia")
    titles = {r["title"] for r in manual_courses.apply_auto(rows, {"duda": text}, TODAY)}
    assert "Nauka pływania: Duda Sport, Yntka" not in titles and len(titles) == 9


def test_duda_filter_pages_need_every_place_section():
    cfg = {"key": "duda", "url": "https://example.test/", "wait": "x", "parser": "activenow", "filter": {"button": "Miejsce", "options": ["Rybnik Yntka", "Rybnik Elektrownia", "Rybnik Boguszowice"]}}
    good = DUDA.read_text(encoding="utf-8")
    only_one = "\n".join(good.split("=== MIEJSCE: Rybnik Elektrownia ===")[0].splitlines())
    calls = []

    def fetcher(url, wait, flt=None):
        calls.append(flt)
        return text_box[0]

    import tempfile
    from datetime import datetime
    from scraper.model import TZ
    now = datetime(2026, 12, 19, 14, 0, tzinfo=TZ)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp)
        text_box = [only_one]
        assert render_fetch.refresh(cfg, out, now, True, fetcher) == "odrzucone" and not (out / "duda.txt").exists()
        text_box = [good]
        assert render_fetch.refresh(cfg, out, now, True, fetcher) == "ok" and (out / "duda.txt").read_text(encoding="utf-8").startswith("# pobrano: 2026-12-19T14:00")
    assert calls[0]["button"] == "Miejsce"
