"""Uruchomienie: python -m scraper.run [--only klucz,klucz] [--offline]

Dla każdego źródła pobiera wydarzenia i zapisuje je w data/raw/<klucz>.json. Gdy źródło
zawiedzie (zmiana strony, awaria), używamy ostatnich dobrych danych i zaznaczamy to w statusie,
więc jedna zepsuta strona nie opróżnia kalendarza.
Wynik: site/events.json oraz site/rybnik.ics.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from datetime import datetime
from pathlib import Path

from . import birthdays, multisport, places
from .model import TZ, Course, Event
from .pipeline import merge, merge_courses, to_ics
from .sources import all_course_sources, all_sources

ROOT = Path(__file__).resolve().parents[1]


def load_raw(path: Path) -> list[Event]:
    if not path.exists():
        return []
    return [Event.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]


def save_raw(path: Path, events: list[Event]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([e.to_dict() for e in events], ensure_ascii=False, indent=1), encoding="utf-8")


def load_raw_courses(path: Path) -> list[Course]:
    if not path.exists():
        return []
    return [Course.from_dict(d) for d in json.loads(path.read_text(encoding="utf-8"))]


def save_raw_courses(path: Path, courses: list[Course]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([c.to_dict() for c in courses], ensure_ascii=False, indent=1), encoding="utf-8")


def run_courses(data_dir: Path, site_dir: Path, now: datetime, wanted: set[str] | None, offline: bool) -> None:
    """Zajęcia stałe: osobny plik site/courses.json. Błąd źródła nie przerywa reszty i nie kasuje starych danych."""
    sources = [s for s in all_course_sources() if not wanted or s.key in wanted]
    all_courses: list[Course] = []
    status = []
    today = now.date().isoformat()
    for src in sources:
        raw_path = data_dir / "raw" / f"courses_{src.key}.json"
        entry = {"key": src.key, "label": src.label, "url": src.url, "ok": True, "stale": False, "count": 0, "error": None}
        try:
            if offline:
                courses = load_raw_courses(raw_path)
                entry["stale"] = True
            else:
                print(f"[{src.key}] pobieram zajęcia…")
                courses = src.fetch_courses(now)
                if not courses and load_raw_courses(raw_path):
                    raise RuntimeError("źródło zwróciło 0 zajęć – zostawiam poprzednie dane")
                save_raw_courses(raw_path, courses)
        except Exception as exc:  # noqa: BLE001
            entry.update(ok=False, stale=True, error=f"{type(exc).__name__}: {exc}"[:300])
            courses = load_raw_courses(raw_path)
            print(f"::warning::[{src.key}] błąd: {entry['error']}")
            traceback.print_exc(file=sys.stderr)
        courses = [c for c in courses if not c.ends or c.ends >= today]
        entry["count"] = len(courses)
        status.append(entry)
        all_courses += courses
        print(f"[{src.key}] {len(courses)} zajęć{' (z cache)' if entry['stale'] else ''}")
    merged = merge_courses(all_courses, {s.key: s.priority for s in all_course_sources()})
    payload = {"generated_at": now.isoformat(timespec="seconds"), "sources": status, "courses": merged}
    try:  # lista miejsc z kartą Multisport: ręczny plik, literówka nie może zatrzymać zajęć
        places = multisport.places_for_site(data_dir)
        if places:
            payload["multisport_places"] = places
    except Exception as exc:  # noqa: BLE001
        print(f"::warning::multisport: {exc}")
    (site_dir / "courses.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(f"Razem: {len(merged)} zajęć z {len(sources)} źródeł")


def run_birthdays(data_dir: Path, site_dir: Path, now: datetime) -> None:
    """Miejsca na urodziny: ręcznie wpisane dane z data/birthdays.json. Zły plik nie psuje reszty strony."""
    try:
        count = birthdays.write(data_dir, site_dir, now)
    except Exception as exc:  # noqa: BLE001 – literówka w ręcznym pliku nie może zatrzymać kalendarza
        print(f"::warning::urodziny: {exc}")
        return
    print(f"Urodziny: {count} miejsc")


def run_places(data_dir: Path, site_dir: Path, now: datetime) -> None:
    """Miejsca na wycieczki: ręcznie wybrana lista z data/places.json. Zły plik nie psuje reszty strony."""
    try:
        count = places.write(data_dir, site_dir, now)
    except Exception as exc:  # noqa: BLE001 – literówka w ręcznym pliku nie może zatrzymać kalendarza
        print(f"::warning::miejsca: {exc}")
        return
    print(f"Miejsca: {count} miejsc")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--site-dir", default=str(ROOT / "site"))
    ap.add_argument("--only", help="lista kluczy źródeł oddzielona przecinkami")
    ap.add_argument("--offline", action="store_true", help="nie pobieraj, złóż stronę z data/raw")
    args = ap.parse_args(argv)

    data_dir, site_dir = Path(args.data_dir), Path(args.site_dir)
    now = datetime.now(TZ)
    wanted = set(args.only.split(",")) if args.only else None
    sources = [s for s in all_sources() if not wanted or s.key in wanted]

    all_events: list[Event] = []
    status = []
    failures = 0
    for src in sources:
        raw_path = data_dir / "raw" / f"{src.key}.json"
        entry = {"key": src.key, "label": src.label, "url": src.url, "city": src.city, "ok": True, "stale": False, "count": 0, "error": None}
        try:
            if args.offline:
                events = [] if src.private else load_raw(raw_path)
                entry["stale"] = True
            else:
                print(f"[{src.key}] pobieram…")
                events = src.fetch(now)
                if not src.private:  # tajne źródła nie trafiają do cache w repozytorium
                    if not events and load_raw(raw_path):
                        raise RuntimeError("źródło zwróciło 0 wydarzeń – zostawiam poprzednie dane")
                    save_raw(raw_path, events)
        except Exception as exc:  # noqa: BLE001 – celowo łapiemy wszystko, źródła są zawodne
            failures += 1
            if src.private:  # komunikat błędu mógłby zawierać tajny adres
                entry.update(ok=False, stale=True, error=f"{type(exc).__name__}: błąd pobierania (szczegóły ukryte)")
                events = []
                print(f"::warning::[{src.key}] {entry['error']}")
            else:
                entry.update(ok=False, stale=True, error=f"{type(exc).__name__}: {exc}"[:300])
                events = load_raw(raw_path)
                print(f"::warning::[{src.key}] błąd: {entry['error']}")
                traceback.print_exc(file=sys.stderr)
        # wyrzucamy to, co już się skończyło (przydatne przy danych z cache)
        today = now.replace(hour=0, minute=0, second=0, microsecond=0)
        events = [e for e in events if (e.end or e.start) >= today]
        entry["count"] = len(events)
        status.append(entry)
        all_events += events
        print(f"[{src.key}] {len(events)} wydarzeń{' (z cache)' if entry['stale'] else ''}")

    merged = merge(all_events, {s.key: s.priority for s in all_sources()})
    site_dir.mkdir(parents=True, exist_ok=True)
    payload = {"generated_at": now.isoformat(timespec="seconds"), "sources": status, "events": merged}
    (site_dir / "events.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    (site_dir / "rybnik.ics").write_text(to_ics(merged, now), encoding="utf-8")
    print(f"Razem: {len(merged)} wydarzeń z {len(sources)} źródeł, błędy: {failures}")
    run_courses(data_dir, site_dir, now, wanted, args.offline)
    run_birthdays(data_dir, site_dir, now)
    run_places(data_dir, site_dir, now)
    return 1 if failures == len(sources) and sources and not args.offline else 0


if __name__ == "__main__":
    raise SystemExit(main())
