"""Wspólny model wydarzenia, niezależny od źródła."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from datetime import datetime
from zoneinfo import ZoneInfo

from .prices import parse_price
from .textutil import norm

TZ = ZoneInfo("Europe/Warsaw")


def parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    dt = datetime.fromisoformat(value)
    return dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)


@dataclass
class Event:
    title: str
    start: datetime
    source: str  # klucz źródła, np. "rybnik_eu"
    url: str
    end: datetime | None = None
    has_time: bool = True  # False gdy znamy tylko datę
    venue: str | None = None
    address: str | None = None
    district: str | None = None
    city: str = "Rybnik"
    categories: list[str] = field(default_factory=list)
    free: bool | None = None  # True / False / None = nie wiadomo
    price: str | None = None
    image: str | None = None
    description: str = ""
    ticket_url: str | None = None

    @property
    def id(self) -> str:
        key = f"{norm(self.title)}|{self.start.isoformat()}|{self.city}"
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        return {
            "title": self.title,
            "start": self.start.isoformat(),
            "end": self.end.isoformat() if self.end else None,
            "has_time": self.has_time,
            "source": self.source,
            "url": self.url,
            "venue": self.venue,
            "address": self.address,
            "district": self.district,
            "city": self.city,
            "categories": self.categories,
            "free": self.free,
            "price": self.price,
            "image": self.image,
            "description": self.description,
            "ticket_url": self.ticket_url,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "Event":
        d = dict(d)
        d["start"] = parse_dt(d["start"])
        d["end"] = parse_dt(d.get("end"))
        return cls(**d)


def set_price_fields(d: dict) -> None:
    """Dopisuje do słownika zajęć liczbową cenę (price_min, price_unit), z której korzysta filtr „cena do … zł”.
    Dla półkolonii bierzemy najniższą cenę spośród ceny ogólnej i cen turnusów."""
    amount, unit = parse_price(d.get("price"), d.get("free"))
    d["turns"] = [dict(t) for t in d.get("turns") or []]  # kopie, żeby nie zmieniać obiektów źródła
    for t in d["turns"]:
        t_amount, t_unit = parse_price(t.get("price"))
        t["price_min"] = t_amount
        if t_amount is not None and (amount is None or t_amount < amount):
            amount, unit = t_amount, t_unit or unit
    d["price_min"], d["price_unit"] = amount, unit


@dataclass
class Course:
    """Zajęcia stałe (kursy, koła, zajęcia dla maluchów). W odróżnieniu od wydarzenia nie mają jednej daty,
    za to mają przedział wieku uczestników i zwykle stały dzień tygodnia."""

    title: str
    source: str
    url: str
    provider: str  # organizator, np. "Dom Kultury w Rybniku - Boguszowicach"
    city: str = "Rybnik"
    venue: str | None = None
    address: str | None = None
    district: str | None = None
    categories: list[str] = field(default_factory=list)
    age_min: int | None = None  # w miesiącach, włącznie; None = bez dolnej granicy
    age_max: int | None = None  # w miesiącach, włącznie; None = bez górnej granicy
    age_label: str | None = None  # zwarty opis do wyświetlenia, np. "6 mies.–6 lat"
    schedule: list[dict] = field(default_factory=list)  # {day: 0=pn..6=nd, start: "16:30", end: "17:00"|None, note: str|None}
    schedule_text: str | None = None  # gdy dni nie da się ustalić: np. "terminy w grafiku"
    price: str | None = None
    free: bool | None = None
    starts: str | None = None  # YYYY-MM-DD
    ends: str | None = None
    kind: str = "zajęcia"  # zajęcia / warsztaty / półkolonie
    # Turnusy (półkolonie): [{start: "2027-01-18", end: "2027-01-22", label, age_min, age_max, age_label, price, note}]
    turns: list[dict] = field(default_factory=list)
    description: str = ""
    instructor: str | None = None
    spots_left: int | None = None
    signup_url: str | None = None
    note: str | None = None  # np. "Zapisy ruszają 04.01.2027"
    manual: bool = False  # dane wpisane ręcznie: pokazujemy prośbę o sprawdzenie u organizatora
    unconfirmed: bool = False  # True = z aktualnych źródeł wynika, że zajęć może teraz nie być (brak w grafiku, stary wpis); strona pokazuje je osobno
    multisport: bool | None = None  # True = organizator albo oficjalna wyszukiwarka Multisport podaje, że przyjmuje kartę (szczegóły w note); None = nie wiadomo

    @property
    def id(self) -> str:
        key = f"{norm(self.title)}|{norm(self.provider)}|{self.city}"
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    def to_dict(self) -> dict:
        d = {k: getattr(self, k) for k in self.__dataclass_fields__}
        d["id"] = self.id
        set_price_fields(d)
        return d

    @classmethod
    def from_dict(cls, d: dict) -> "Course":
        d = {k: v for k, v in d.items() if k in cls.__dataclass_fields__}
        return cls(**d)
