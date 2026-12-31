"""Lista źródeł. Żeby dodać kolejne źródło: napisz klasę Source albo dopisz wpis TribeSource."""
from __future__ import annotations

from .base import CourseSource, Source
from .biblioteka import Biblioteka
from .dk_chwalowice import DkChwalowice
from .focus_park import FocusPark
from .galeria_rzeczna import GaleriaRzeczna
from .ical import sources_from_config as ical_sources
from .juliusz import Juliusz
from .kopalnia_ignacy import KopalniaIgnacy
from .manual import Manual
from .manual_courses import ManualCourses
from .mok_radlin import MokRadlin
from .mok_zory import MokZory, MokZoryCourses
from .rybnicka_news import RybnickaNews
from .rybnik_eu import RybnikEu
from .strefa_zajec import StrefaZajec
from .teatr_ziemi import TeatrZiemi
from .tribe import TribeSource


def all_sources() -> list[Source]:
    return [
        RybnikEu(),
        DkChwalowice(),
        TribeSource(
            "dk_boguszowice",
            "Dom Kultury Boguszowice",
            "https://dkboguszowice.pl",
            page_url="https://dkboguszowice.pl/wydarzenia/",
            default_venue="Dom Kultury Boguszowice",
            default_district="Boguszowice",
            priority=65,
        ),
        Biblioteka(),
        TeatrZiemi(),
        GaleriaRzeczna(),
        KopalniaIgnacy(),
        Juliusz(),
        FocusPark(),
        RybnickaNews(),
        MokRadlin(),
        MokZory(),
        *ical_sources(),
        Manual(),
    ]


def all_course_sources() -> list[CourseSource]:
    return [StrefaZajec(), MokZoryCourses(), ManualCourses()]
