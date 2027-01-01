"""Strażnik źródeł i rejestr źródeł: wszystko offline, na krótkich próbkach HTML."""
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


watch = load("watch_sources")
render_registry = load("render_registry")

IMAGE_ONLY = "<html><head><title>Grafik</title></head><body><h1>Grafik zajęć</h1><img src='grafik.jpg'><p>Zapraszamy</p></body></html>"
TEXT_SCHEDULE = """<html><head><title>Grafik</title></head><body><h1>Grafik zajęć</h1>
<table><tr><td>poniedziałek</td><td>16:00</td><td>Smyki</td></tr><tr><td>wtorek</td><td>17:30</td><td>Nutki</td></tr>
<tr><td>środa</td><td>10:00</td><td>Maluszki</td></tr><tr><td>czwartek</td><td>16:15</td><td>Taniec</td></tr>
<tr><td>piątek</td><td>17:00</td><td>Judo</td></tr><tr><td>sobota</td><td>9:00</td><td>Akrobatyka</td></tr></table>
<script>var nonce = "abc123";</script></body></html>"""


def test_fingerprint_html_ignores_scripts_and_counts_schedule_signals():
    fp = watch.fingerprint(TEXT_SCHEDULE)
    assert fp["kind"] == "html" and fp["times"] == 6 and fp["days"] == 6 and fp["readable"] is True
    assert "abc123" not in " ".join(fp["_lines_text"])
    assert watch.fingerprint(IMAGE_ONLY)["readable"] is False


def test_fingerprint_same_text_same_hash_and_does_not_store_page_text():
    a, b = watch.fingerprint(TEXT_SCHEDULE), watch.fingerprint(TEXT_SCHEDULE.replace("abc123", "zzz999"))
    assert a["hash"] == b["hash"]
    stored = {k: v for k, v in a.items() if k != "_lines_text"}
    assert "Smyki" not in json.dumps(stored, ensure_ascii=False)


def test_fingerprint_image_changes_are_reported():
    old = watch.fingerprint(b"RIFF\x10\x00\x00\x00WEBPVP8 aaaa", "image/webp", "https://x.pl/uro1.webp")
    assert old["kind"] == "image" and old["size"] == 20 and old["readable"] is False
    same = watch.fingerprint(b"RIFF\x10\x00\x00\x00WEBPVP8 aaaa", "", "https://x.pl/uro1.webp")
    assert watch.compare(old, same, None) == []
    new = watch.fingerprint(b"RIFF\x12\x00\x00\x00WEBPVP8 aaaaaa", "image/webp", "https://x.pl/uro1.webp")
    events = watch.compare(old, new, None)
    assert [e["type"] for e in events] == ["changed"] and "obrazek" in events[0]["text"]


def test_fingerprint_pdf_and_pdf_links():
    fp = watch.fingerprint(b"%PDF-1.4 abc", "application/pdf", "https://x.pl/plan.pdf")
    assert fp["kind"] == "pdf" and fp["size"] == 12
    page = watch.fingerprint("<body><a href='/plan.pdf'>Plan</a><a href='/x.html'>x</a></body>")
    assert page["pdf_links"] == ["/plan.pdf"]


def test_compare_first_measurement_is_baseline_and_unchanged_is_silent():
    fp = watch.fingerprint(IMAGE_ONLY)
    assert [e["type"] for e in watch.compare(None, fp, None)] == ["baseline"]
    stored = {k: v for k, v in fp.items() if k != "_lines_text"}
    assert watch.compare(stored, watch.fingerprint(IMAGE_ONLY), None) == []


def test_compare_reports_added_lines_new_pdf_and_readable_schedule():
    old = {k: v for k, v in watch.fingerprint(IMAGE_ONLY).items() if k != "_lines_text"}
    new = watch.fingerprint(TEXT_SCHEDULE.replace("</body>", "<a href='/nowy-plan.pdf'>Plan 2027</a></body>"))
    types = [e["type"] for e in watch.compare(old, new, None)]
    assert types == ["changed", "pdf", "readable"]
    changed = watch.compare(old, new, None)[0]
    assert any("Maluszki" in ln for ln in changed["added"])


def test_compare_down_is_reported_once_then_up():
    fp = {k: v for k, v in watch.fingerprint(IMAGE_ONLY).items() if k != "_lines_text"}
    assert [e["type"] for e in watch.compare(fp, None, "HTTPError: 403")] == ["down"]
    still_down = dict(fp, error="HTTPError: 403", failures=1)
    assert watch.compare(still_down, None, "HTTPError: 403") == []
    assert [e["type"] for e in watch.compare(still_down, watch.fingerprint(IMAGE_ONLY), None)] == ["up"]


def test_render_report_empty_when_nothing_to_say():
    rows = [{"source": "A", "url": "https://a.pl", "why": "", "events": []}]
    assert watch.render_report(rows, "2026-12-21") == ""
    rows[0]["events"] = [{"type": "changed", "text": "treść się zmieniła", "added": ["Nowy grafik"], "more": 2}]
    text = watch.render_report(rows, "2026-12-21")
    assert "## Zmienione strony (1)" in text and "`Nowy grafik`" in text and "jeszcze 2" in text


def test_main_offline_run_writes_state_then_reports_change(tmp_path):
    reg = {"updated": "x", "statuses": {}, "sections": [], "sources": [
        {"id": "t", "name": "Test", "section": "zajęcia", "status": "reczne", "how": "", "urls": [], "notes": "",
         "watch": [{"url": "https://przyklad.pl/grafik", "why": "grafik"}]}]}
    (tmp_path / "reg.json").write_text(json.dumps(reg), encoding="utf-8")
    samples = tmp_path / "samples"
    samples.mkdir()
    sample = samples / f"{watch._h('https://przyklad.pl/grafik', 16)}.html"
    args = ["--registry", str(tmp_path / "reg.json"), "--state", str(tmp_path / "state.json"),
            "--report", str(tmp_path / "report.md"), "--offline-dir", str(samples)]
    sample.write_text(IMAGE_ONLY, encoding="utf-8")
    assert watch.main(args) == 0
    assert "Pierwszy pomiar" in (tmp_path / "report.md").read_text(encoding="utf-8")
    assert watch.main(args) == 0 and not (tmp_path / "report.md").exists()  # bez zmian = bez raportu
    sample.write_text(TEXT_SCHEDULE, encoding="utf-8")
    watch.main(args)
    report = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert "Grafik zrobił się czytelny" in report and "Zmienione strony" in report
    state = json.loads((tmp_path / "state.json").read_text(encoding="utf-8"))
    assert state["https://przyklad.pl/grafik"]["readable"] is True


# --- rejestr źródeł ---------------------------------------------------------------------------

REGISTRY = json.loads((ROOT / "data" / "sources_registry.json").read_text(encoding="utf-8"))


def test_registry_is_consistent():
    ids = [s["id"] for s in REGISTRY["sources"]]
    assert len(ids) == len(set(ids))
    for s in REGISTRY["sources"]:
        assert s["status"] in REGISTRY["statuses"], s["id"]
        assert s["section"] in REGISTRY["sections"], s["id"]
        assert s["name"] and s["how"], s["id"]
        for url in s["urls"] + [w["url"] for w in s["watch"]]:
            assert url.startswith("https://"), (s["id"], url)


def test_registry_covers_things_we_were_asked_to_check():
    text = json.dumps(REGISTRY, ensure_ascii=False).lower()
    for needle in ["formini", "masterworks", "kejza", "przygoda", "magma", "bricks 4 kidz", "twój robot", "biletyna", "klub rodzica", "kreatywne dzieci"]:
        assert needle in text, needle


def test_every_hand_entered_source_is_watched():
    for s in REGISTRY["sources"]:
        if s["status"] == "reczne" and s["urls"] and s["id"] not in {"manual_events", "pk_przeglad", "dance4kids", "dk_niedobczyce", "places_slaskie_travel"}:
            assert s["watch"], f"{s['id']}: wpis ręczny bez obserwacji"


def test_registry_renders_every_source():
    md = render_registry.render(REGISTRY)
    for s in REGISTRY["sources"]:
        assert s["name"] in md
