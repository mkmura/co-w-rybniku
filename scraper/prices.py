"""Cena z opisu organizatora na liczbę (do filtra „cena do … zł”).

Bierzemy pierwszą kwotę, bo organizatorzy zaczynają od ceny podstawowej, a zniżki podają potem
(„690 zł za turnus, 50 zł mniej za drugie dziecko”). Jednostki bywają różne (turnus, miesiąc, jedno zajęcie),
więc zapamiętujemy też jednostkę, a strona przypomina, że filtr jest orientacyjny.
"""
from __future__ import annotations

import re

AMOUNT = re.compile(r"(?P<int>\d{1,3}(?:[ \u00a0]\d{3})+|\d+)(?:[.,](?P<dec>\d{1,2}))?\s*(?:zł|zl|pln)\b", re.I)
DISCOUNT_AFTER = re.compile(r"^\s*(?:mniej|taniej|zniżk|rabat|zaliczk)", re.I)
DISCOUNT_BEFORE = re.compile(r"(?:zniżk\w*|rabat\w*|zaliczk\w*)\W{0,3}(?:\w+\W{1,3}){0,1}$", re.I)
UNITS = [
    ("turnus", re.compile(r"turnus", re.I)),
    ("miesiąc", re.compile(r"mies|m-c|/m\b", re.I)),
    ("zajęcia", re.compile(r"zaj[eę]ci|wej[śs]ci|lekcj|godz|spotkani|warsztat|jednorazow", re.I)),
]


def parse_price(text: str | None, free: bool | None = None) -> tuple[float | None, str | None]:
    """Zwraca (kwota w zł albo None, jednostka albo None). Zajęcia oznaczone jako bezpłatne mają kwotę 0."""
    if text:
        for m in AMOUNT.finditer(text):
            if DISCOUNT_AFTER.match(text[m.end():m.end() + 14]) or DISCOUNT_BEFORE.search(text[max(0, m.start() - 28):m.start()]):
                continue
            amount = float(m.group("int").replace(" ", "").replace("\u00a0", "") + ("." + m.group("dec") if m.group("dec") else ""))
            tail = text[m.end():m.end() + 32]
            unit = next((name for name, rx in UNITS if rx.search(tail)), None)
            return amount, unit
    if free is True:
        return 0.0, None
    return None, None
