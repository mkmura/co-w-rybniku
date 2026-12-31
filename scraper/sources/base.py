from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime

from ..model import Course, Event


class Source(ABC):
    """Jedno źródło wydarzeń. Podklasa implementuje fetch(); parsowanie trzymamy
    w osobnych funkcjach czystych, żeby dało się je testować na zapisanych plikach."""

    key: str  # krótki identyfikator, np. "rybnik_eu"
    label: str  # nazwa dla ludzi
    url: str  # strona źródła (do stopki)
    city: str = "Rybnik"
    priority: int = 50  # wyższy = bardziej wiarygodne przy łączeniu duplikatów
    private: bool = False  # adres źródła jest tajny: bez cache w repozytorium i bez adresu w błędach

    @abstractmethod
    def fetch(self, now: datetime) -> list[Event]:
        ...


class CourseSource(ABC):
    """Źródło zajęć stałych (nie wydarzeń). Działa tak samo jak Source, ale zwraca Course."""

    key: str
    label: str
    url: str
    city: str = "Rybnik"
    priority: int = 50

    @abstractmethod
    def fetch_courses(self, now: datetime) -> list[Course]:
        ...
