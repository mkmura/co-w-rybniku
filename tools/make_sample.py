"""Buduje przykładowe site/events.json z plików testowych (bez internetu).

    python tools/make_sample.py [katalog_wyjściowy]

Służy do podglądu strony i rozwoju frontu. Nie używaj tego wyniku na produkcji.
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scraper import run  # noqa: E402
from scraper.model import TZ  # noqa: E402
from scraper.sources import biblioteka, dk_chwalowice, focus_park, galeria_rzeczna, juliusz, kopalnia_ignacy, manual_courses, mok_radlin, rybnik_eu, strefa_zajec, teatr_ziemi, tribe  # noqa: E402

FIX = ROOT / "tests" / "fixtures"
NOW = datetime.now(TZ)


def read(name: str) -> str:
    return (FIX / name).read_text(encoding="utf-8")


def main() -> None:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site"
    data = Path(tempfile.mkdtemp())
    items = rybnik_eu.parse_list(json.loads(read("rybnik_list.json")))
    detail = rybnik_eu.parse_detail(read("rybnik_detail.html"))
    city = [rybnik_eu.build_event(i, detail if "mozdzer" in i.url else None) for i in items]
    sets = {
        "rybnik_eu": city,
        "dk_chwalowice": dk_chwalowice.parse_repertuar(read("dkchwalowice_repertuar.html"), NOW),
        "dk_boguszowice": tribe.parse_events(json.loads(read("tribe_boguszowice.json")), "dk_boguszowice", "Rybnik", "Dom Kultury Boguszowice", None, "Boguszowice"),
        "biblioteka": biblioteka.parse_events(json.loads(read("biblioteka_wydarzenie.json")), {123: "Filia nr 2", 268: "Biblioteka Główna"}, {14: "Spotkania autorskie"}, NOW),
        "teatr_ziemi": teatr_ziemi.parse_listing(read("teatr_wydarzenia.html")),
        "mok_radlin": mok_radlin.parse_harmonogram(read("radlin_harmonogram.html")),
        "kopalnia_ignacy": [kopalnia_ignacy.parse_event_page(read("kopalnia_event.html"), "https://www.kopalniaignacy.pl/wydarzenia/szczodre-gody-spotkanie-astronomiczne-w-kopalni-ignacy/")],
        "focus_park": [
            e
            for e in [focus_park.build_event(focus_park.parse_list(read("focus_list.html"))[1], focus_park.parse_detail(read("focus_detail.html")), NOW.date())]
            if e
        ],
        "juliusz": [
            juliusz.build_event(i, juliusz.parse_detail(read("juliusz_detail.html")) if "dlon" in i.url else None)
            for i in juliusz.parse_list(read("juliusz_list.html"))
        ],
        "galeria_rzeczna": (
            galeria_rzeczna.combine(
                galeria_rzeczna.parse_program(json.loads(read("galeria_posts.json"))),
                galeria_rzeczna.parse_cycle(json.loads(read("galeria_posts.json"))),
            )
            + galeria_rzeczna.parse_exhibitions(read("galeria_wystawy.html"), NOW.date())
        ),
    }
    for key, events in sets.items():
        run.save_raw(data / "raw" / f"{key}.json", events)
    # zajęcia: karty ze Strefy Zajęć (zapisane strony) + wpisy ręczne z data/courses.json
    company = strefa_zajec.COMPANIES[0]
    rows = strefa_zajec.parse_listing(read("strefa_listing.html"))
    details = {"Nutki": read("strefa_detail_nutki.html"), "Hip-Hop": read("strefa_detail_hiphop.html")}
    courses = [
        c for r in rows
        for c in strefa_zajec.build_courses(r, strefa_zajec.parse_detail(details[r["title"]]) if r["title"] in details else None, company, NOW.date())
    ]
    run.save_raw_courses(data / "raw" / "courses_strefa_zajec.json", courses)
    run.save_raw_courses(data / "raw" / "courses_manual_courses.json", manual_courses.ManualCourses().fetch_courses(NOW))

    shutil.copy(ROOT / "data" / "multisport.json", data / "multisport.json")  # lista miejsc z kartą Multisport to dane prawdziwe
    shutil.copy(ROOT / "data" / "birthdays.json", data / "birthdays.json")  # urodziny to dane prawdziwe, wpisywane ręcznie
    run.main(["--offline", "--data-dir", str(data), "--site-dir", str(out)])
    for name in ("events.json", "courses.json"):
        payload = json.loads((out / name).read_text(encoding="utf-8"))
        payload["sample"] = True
        (out / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
