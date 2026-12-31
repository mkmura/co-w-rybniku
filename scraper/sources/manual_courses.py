"""Zajęcia wpisane ręcznie (data/courses.json): organizatorzy bez strony, którą da się czytać automatycznie.

Tylko dla miejsc, które pokazują ofertę wyłącznie w obrazkach albo w serwisach zamkniętych dla programów.
Każdy taki wpis na stronie dostaje dopisek „sprawdź u organizatora”. Gdy organizator ma czytelną stronę
albo kalendarz, lepiej napisać dla niego źródło automatyczne.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime
from pathlib import Path

from .. import activenow
from ..ages import parse_age
from ..model import Course
from ..textutil import clean, detect_district
from .base import CourseSource

PATH = Path(__file__).resolve().parents[2] / "data" / "courses.json"
RENDERED_DIR = Path(__file__).resolve().parents[2] / "data" / "raw" / "rendered"
DAYS = {"pn": 0, "wt": 1, "sr": 2, "śr": 2, "cz": 3, "czw": 3, "pt": 4, "sb": 5, "nd": 6}


ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
KINDS = {"zajęcia", "warsztaty", "półkolonie"}


def _date(value) -> str | None:
    value = str(value or "").strip()
    return value if ISO_DATE.match(value) else None


def parse_turns(rows) -> list[dict]:
    """Turnusy półkolonii. Wpis bez poprawnej daty początku pomijamy; wiek turnusu może różnić się od wieku całości."""
    turns = []
    for t in rows or []:
        start = _date(t.get("start"))
        if not start:
            continue
        end = _date(t.get("end")) or start
        if end < start:
            continue
        age = parse_age(t.get("age"), strict=False)
        turns.append({
            "start": start,
            "end": end,
            "label": clean(t.get("label")) or None,
            "age_min": age.min_m if age else None,
            "age_max": age.max_m if age else None,
            "age_label": age.label if age else None,
            "price": t.get("price"),
            "note": clean(t.get("note")) or None,
        })
    turns.sort(key=lambda t: (t["start"], t["label"] or ""))
    return turns


def _matches(g, auto: dict, venues: dict) -> bool:
    """Czy grupa z harmonogramu należy do wpisu. Pola "auto": venue (basen Lionków, z dnia tygodnia), place (miejsce z filtra
    ActiveNow), kind (rodzaj grupy) i label (wyrażenie regularne dla nazwy grupy). Bez "label" rodzaj domyślnie to „ogolne”."""
    if auto.get("place") and g.place != auto["place"]:
        return False
    if auto.get("venue") and venues.get(g.day) != auto["venue"]:
        return False
    if auto.get("kind") or not auto.get("label"):
        if g.kind != auto.get("kind", "ogolne"):
            return False
    return not auto.get("label") or bool(re.search(auto["label"], g.label, re.I))


def apply_auto(rows: list[dict], texts: dict[str, str], today: date, report: list[str] | None = None) -> list[dict]:
    """Wpisy z polem "auto" dostają godziny i terminy kursów z harmonogramu czytanego automatycznie (ActiveNow).

    Wiek i opis zostają z pliku, cena też, chyba że wpis ma "price": true, wtedy bierzemy ją z harmonogramu. Gdy nie ma
    tekstu (albo sekcji miejsca), parser niczego w nim nie znalazł albo wszystkie kursy już się skończyły (tekst jest
    nieświeży), wpis zostaje taki, jak ręcznie wpisany. Gdy harmonogram jest świeży, a dla wpisu nie ma w nim żadnej grupy,
    zajęcia są chwilowo niedostępne i wpisu nie pokazujemy. Grupy, których nie ma w żadnym wpisie, trafiają do `report`:
    to nowe zajęcia, które ktoś powinien dopisać do data/courses.json."""
    parsed: dict[str, tuple] = {}
    used: dict[str, set] = {}
    out = []
    for row in rows:
        auto = row.get("auto")
        if not auto:
            out.append(row)
            continue
        key = auto.get("source", "")
        if key not in parsed:
            text = texts.get(key, "")
            live = [g for g in activenow.parse_groups(text) if not g.date_to or g.date_to >= today] if text else []
            parsed[key] = (live, activenow.parse_venues(text) if text else {}, activenow.fetched_at(text), "lista rezerwowa" in text.lower(), activenow.places_in(text) if text else set())
            used[key] = set()
        live, venues, fetched, reserve, places = parsed[key]
        if not live or (auto.get("place") and auto["place"] not in places):
            out.append(row)
            continue
        mine = [g for g in live if _matches(g, auto, venues)]
        used[key].update(mine)
        if not mine:
            continue
        terms = activenow.describe_terms(mine)
        stamp = ""
        try:
            stamp = f" (stan z {date.fromisoformat((fetched or '')[:10]).strftime('%d.%m.%Y')})"
        except ValueError:
            pass
        remark = str(row.get("note") or "").split(" Dane wpisane ręcznie")[0].strip()
        waitlist = " Przy części grup jest lista rezerwowa." if reserve else ""
        price = activenow.summarize_price(mine) if auto.get("price") else None
        closing = (
            "Cena z systemu zapisów zależy od kursu i liczby lekcji, wiek wpisano ręcznie, sprawdź aktualność u organizatora."
            if price else "Cenę i wiek wpisano ręcznie, sprawdź aktualność u organizatora."
        )
        note = f"{remark} Harmonogram czytany automatycznie z systemu zapisów ActiveNow{stamp}.{waitlist} {closing}".strip()
        description = (f"Terminy kursów: {terms}. " if terms else "") + str(row.get("description") or "")
        schedule = [{**s, "day": activenow.DAY_ABBR[s["day"]]} for s in activenow.to_schedule(mine, plain=bool(auto.get("plain")))]
        out.append({**row, "schedule": schedule, "note": note, "description": description, **({"price": price} if price else {})})
    if report is not None:
        for key, (live, *_rest) in parsed.items():
            for g in live:
                if g not in used[key]:
                    where = f"{g.place}, " if g.place else ""
                    report.append(f"{key}: grupa bez wpisu w data/courses.json: {where}{activenow.DAY_ABBR[g.day]} {g.start}–{g.end} {g.label}")
    return out


def read_rendered(keys: set[str], directory: Path = RENDERED_DIR) -> dict[str, str]:
    texts = {}
    for key in keys:
        path = directory / f"{key}.txt"
        if path.exists():
            texts[key] = path.read_text(encoding="utf-8")
    return texts


def parse_manual_courses(rows: list[dict]) -> list[Course]:
    out = []
    for row in rows:
        if not row.get("title") or not row.get("provider") or not str(row.get("url", "")).startswith(("http://", "https://")):
            continue  # wpis niekompletny: pomijamy, żeby nie zepsuć reszty
        age = parse_age(row.get("age"), strict=False)
        schedule = []
        for s in row.get("schedule", []):
            day = DAYS.get(str(s.get("day", "")).lower())
            if day is not None:  # sam dzień wystarczy; godzina bywa nieznana
                schedule.append({"day": day, "start": s.get("start"), "end": s.get("end"), "note": s.get("note")})
        turns = parse_turns(row.get("turns"))
        kind = row.get("kind") if row.get("kind") in KINDS else "zajęcia"
        out.append(Course(
            title=clean(row["title"]),
            source="manual_courses",
            url=row["url"],
            provider=clean(row["provider"]),
            city=row.get("city", "Rybnik"),
            venue=row.get("venue"),
            address=row.get("address"),
            district=row.get("district") or detect_district(row.get("venue"), row.get("address")),
            categories=row.get("categories") or ["Inne"],
            age_min=age.min_m if age else None,
            age_max=age.max_m if age else None,
            age_label=age.label if age else None,
            schedule=schedule,
            schedule_text=row.get("schedule_text"),
            price=row.get("price"),
            free=row.get("free"),
            kind=kind,
            turns=turns,
            starts=_date(row.get("starts")) or (turns[0]["start"] if turns else None),
            ends=_date(row.get("ends")) or (max(t["end"] for t in turns) if turns else None),
            description=clean(row.get("description"))[:480],
            signup_url=row.get("signup_url"),
            note=row.get("note"),
            multisport=True if row.get("multisport") is True else None,
            unconfirmed=row.get("unconfirmed") is True,
            manual=True,
        ))
    return out


class ManualCourses(CourseSource):
    key = "manual_courses"
    label = "Zajęcia dopisane ręcznie"
    url = ""
    priority = 30

    def fetch_courses(self, now: datetime) -> list[Course]:
        if not PATH.exists():
            return []
        rows = json.loads(PATH.read_text(encoding="utf-8"))
        keys = {r["auto"].get("source", "") for r in rows if r.get("auto")}
        report: list[str] = []
        merged = apply_auto(rows, read_rendered(keys), now.date(), report)
        for line in report[:10]:
            print(f"::notice::{line}")  # nowa grupa w systemie zapisów, której nie ma jeszcze w courses.json
        return parse_manual_courses(merged)
