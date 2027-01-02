"""Miejsca na wycieczki z dziećmi: wczytanie i sprawdzenie data/places.json, zapis do site/places.json.

To lista wybierana ręcznie (park linowy, zoo, basen, szlak, kopalnia, muzeum), a nie zrzut z map, bo w Google
jako „atrakcja” bywa wpisany nawet głaz. Największe ryzyko to pinezka w złym miejscu (zamienione szerokość
i długość, literówka w cyfrze), dlatego `validate` sprawdza, że każdy punkt leży w okolicy Rybnika, a strona
dostaje odległość w linii prostej policzoną ze współrzędnych.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from math import asin, cos, radians, sin, sqrt
from pathlib import Path

# kolejność = kolejność przycisków na stronie
KINDS = ["Park linowy", "Zoo i zwierzęta", "Basen i kąpielisko", "Nauka i technika", "Muzea i zabytki",
         "Szlak i przyroda", "Zabawa i rozrywka"]
INDOOR = {"in", "out", "both"}
PLACE_ID_RE = re.compile(r"^ChIJ[A-Za-z0-9_-]{20,}$")
ID_RE = re.compile(r"^[a-z0-9_]+$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
RYBNIK = (50.0971, 18.5463)  # środek miasta, od niego liczymy odległości
MAX_KM = 100                 # dalej niż to nie jest wycieczka na jeden dzień; łapie też zamienione współrzędne


def distance_km(lat: float, lon: float, origin: tuple[float, float] = RYBNIK) -> float:
    """Odległość w linii prostej (wzór haversine), w km."""
    la1, lo1, la2, lo2 = map(radians, (origin[0], origin[1], lat, lon))
    a = sin((la2 - la1) / 2) ** 2 + cos(la1) * cos(la2) * sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(a))


def validate(data: dict) -> list[str]:
    """Zwraca listę problemów (pusta, gdy wszystko w porządku)."""
    problems: list[str] = []
    places = data.get("places")
    if not isinstance(places, list) or not places:
        return ["brak listy places"]
    seen_ids: set[str] = set()
    seen_names: set[str] = set()
    for i, p in enumerate(places):
        where = p.get("id") or f"#{i}"

        def bad(msg: str) -> None:
            problems.append(f"{where}: {msg}")

        if not ID_RE.match(p.get("id") or ""):
            bad("id ma mieć małe litery, cyfry i _")
        if p.get("id") in seen_ids:
            bad("powtórzone id")
        seen_ids.add(p.get("id"))
        if p.get("name") in seen_names:
            bad("powtórzona nazwa")
        seen_names.add(p.get("name"))
        for key in ("name", "town", "blurb", "checked"):
            if not isinstance(p.get(key), str) or not p[key].strip():
                bad(f"brak pola {key}")
        if p.get("kind") not in KINDS:
            bad(f"nieznany rodzaj {p.get('kind')!r}")
        if p.get("indoor") not in INDOOR:
            bad("indoor to in, out albo both")
        if isinstance(p.get("checked"), str) and not DATE_RE.match(p["checked"]):
            bad("checked ma mieć postać RRRR-MM-DD")
        if "free" in p and not isinstance(p["free"], bool):
            bad("free to true (wstęp bezpłatny), false (płatny) albo brak pola (brak = nie wiadomo)")

        lat, lon = p.get("lat"), p.get("lon")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (lat, lon)):
            bad("lat i lon mają być liczbami")
        else:
            if not (49 <= lat <= 51.3 and 17.2 <= lon <= 20.3):
                bad(f"współrzędne {lat}, {lon} są poza Śląskiem (zamienione lat i lon?)")
            elif distance_km(lat, lon) > MAX_KM:
                bad(f"{distance_km(lat, lon):.0f} km od Rybnika, więcej niż {MAX_KM}")

        lo, hi = p.get("age_min"), p.get("age_max")
        for label, val in (("age_min", lo), ("age_max", hi)):
            if val is not None and (not isinstance(val, int) or isinstance(val, bool) or not 0 <= val <= 216):
                bad(f"{label} to miesiące (0–216)")
        if isinstance(lo, int) and isinstance(hi, int) and lo > hi:
            bad("age_min jest większe niż age_max")
        if (lo is not None or hi is not None) and not p.get("age_label"):
            bad("jest wiek, ale brak age_label")

        if p.get("place_id") is not None and not PLACE_ID_RE.match(str(p["place_id"])):
            bad("place_id to identyfikator miejsca z Map Google (zaczyna się od ChIJ)")
        if p.get("url") is not None and not re.match(r"^https?://", str(p["url"])):
            bad("url ma zaczynać się od http:// albo https://")
        if p.get("url_label") is not None and (not isinstance(p["url_label"], str) or not 0 < len(p["url_label"]) <= 40):
            bad("url_label to krótki tekst (do 40 znaków) na przycisku linku")
        if p.get("url_label") and not p.get("url"):
            bad("url_label bez url")
        src = p.get("source") or {}
        if not src.get("label") or not str(src.get("url", "")).startswith("https://"):
            bad("brak source (skąd wiemy, gdzie to jest)")
    # dwa różne wpisy na tym samym punkcie to zwykle skopiowany wpis
    coords = [(p.get("lat"), p.get("lon"), p.get("id")) for p in places if isinstance(p.get("lat"), (int, float))]
    for a in range(len(coords)):
        for b in range(a + 1, len(coords)):
            if coords[a][:2] == coords[b][:2]:
                problems.append(f"{coords[a][2]} i {coords[b][2]}: te same współrzędne")
    return problems


def load(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    problems = validate(data)
    if problems:
        raise ValueError("data/places.json: " + "; ".join(problems))
    return data


def build(data: dict, now: datetime) -> dict:
    """Wynik dla strony: z odległością od Rybnika, od najbliższych."""
    places = []
    for p in data["places"]:
        item = {k: v for k, v in p.items() if not k.startswith("_")}
        item["km"] = round(distance_km(p["lat"], p["lon"]))
        places.append(item)
    places.sort(key=lambda p: (p["km"], p["name"]))
    return {"generated_at": now.isoformat(timespec="seconds"), "updated": data.get("updated"),
            "origin": {"name": "Rybnik", "lat": RYBNIK[0], "lon": RYBNIK[1]}, "kinds": KINDS, "places": places}


def write(data_dir: Path, site_dir: Path, now: datetime) -> int:
    """Zapisuje site/places.json. Zwraca liczbę miejsc (0, gdy pliku z danymi nie ma)."""
    src = data_dir / "places.json"
    if not src.exists():
        return 0
    payload = build(load(src), now)
    (site_dir / "places.json").write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return len(payload["places"])
