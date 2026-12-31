"""Wydarzenia dopisywane ręcznie (np. z Facebooka) – plik data/manual.json.

Facebooka nie czytamy automatycznie (wymaga logowania, jest wbrew regulaminowi i szybko się psuje).
Zamiast tego linkujemy do wydarzenia na FB i wpisujemy podstawowe dane ręcznie.
Format wpisu: patrz data/manual.json i README.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from ..model import Event, parse_dt
from ..textutil import classify, clean, detect_district, detect_free
from .base import Source

PATH = Path(__file__).resolve().parents[2] / "data" / "manual.json"


def parse_manual(rows: list[dict]) -> list[Event]:
    events = []
    for row in rows:
        if not row.get("title") or not row.get("start") or not row.get("url"):
            continue  # wpis niekompletny – pomijamy zamiast psuć całość
        if not str(row["url"]).startswith(("http://", "https://")):
            continue  # link trafia do href na stronie, więc przepuszczamy tylko http(s)
        start = parse_dt(row["start"])
        free = row.get("free")
        if free is None:
            free = detect_free(row.get("description"))
        events.append(
            Event(
                title=clean(row["title"]),
                start=start,
                end=parse_dt(row.get("end")),
                has_time=not (start.hour == 0 and start.minute == 0),
                source="manual",
                url=row["url"],
                venue=row.get("venue"),
                address=row.get("address"),
                district=row.get("district") or detect_district(row.get("venue"), row.get("address")),
                city=row.get("city", "Rybnik"),
                categories=row.get("categories") or classify(row["title"], row.get("description")),
                free=free,
                price=row.get("price"),
                image=row.get("image"),
                description=clean(row.get("description"))[:400],
                ticket_url=row.get("ticket_url"),
            )
        )
    return events


class Manual(Source):
    key = "manual"
    label = "Dodane ręcznie (np. z Facebooka)"
    url = ""
    priority = 90  # ręczna korekta wygrywa przy duplikatach

    def fetch(self, now: datetime) -> list[Event]:
        if not PATH.exists():
            return []
        rows = json.loads(PATH.read_text(encoding="utf-8"))
        return [e for e in parse_manual(rows) if (e.end or e.start) >= now.replace(hour=0, minute=0)]
