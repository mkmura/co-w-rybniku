"""Łączenie źródeł: usuwanie duplikatów, sortowanie, eksport JSON i kalendarza .ics."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
import re
from difflib import SequenceMatcher

from .ages import age_from_text
from .model import Course, Event, set_price_fields
from .textutil import find_start_times, norm


def _similar(a: str, b: str) -> bool:
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    da, db = re.findall(r"\d+", na), re.findall(r"\d+", nb)
    if da and db and da != db:
        return False  # „Żak U8” i „Żak U9” to różne grupy, choć tytuły są prawie takie same
    if na == nb or na in nb or nb in na:
        return True
    return SequenceMatcher(None, na, nb).ratio() >= 0.85


# słowa, które nic nie mówią o tym, które to wydarzenie (miasto, rodzaj miejsca, spójniki)
_GENERIC_WORDS = {"rybnik", "rybnick", "koscio", "parafi", "sanktu", "bazyli", "kaplic", "katedr", "wydarz",
                  "zapras", "serdec", "polecam", "miejsk", "gminn"}


def _stems(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", norm(text))
    return {w[:6] for w in words if len(w) >= 5 and w[:6] not in _GENERIC_WORDS and w[:7] != "rybnick"}


def _related(a: Event, b: Event) -> bool:
    """To samo wydarzenie opisane różnymi tytułami: „Koncerty noworoczne w rybnickich kościołach” z kalendarza miasta
    i „Koncert noworoczny – Kościół w Kłokocinie” z artykułu. Wymagamy tej samej godziny (co do minuty), braku
    sprzecznych miejsc i co najmniej dwóch wspólnych słów kluczowych, żeby nie sklejać dwóch różnych koncertów."""
    if not (a.has_time and b.has_time and a.start == b.start and a.city == b.city):
        return False
    if a.venue and b.venue and not _similar(a.venue, b.venue):
        return False
    return len(_stems(a.title) & _stems(b.title)) >= 2


def fill_time(ev: Event) -> Event:
    """Wydarzenie bez godziny, której organizator nie podał w polu, ale wpisał ją w opisie („godz. 18”, „o 17.00”).

    Dotyczy tylko wydarzeń jednodniowych: wystawa trwająca miesiąc nie ma jednej godziny rozpoczęcia. Gdy w tekście
    jest kilka różnych godzin (grupy wiekowe), bierzemy najwcześniejszą i nie zgadujemy końca."""
    if ev.has_time or (ev.end and ev.end.date() != ev.start.date()):
        return ev
    times = find_start_times(f"{ev.title}. {ev.description}")
    if not times:
        return ev
    (h, m), end = min(times, key=lambda t: t[0])
    if len({t[0] for t in times}) > 1:
        end = None
    start = ev.start.replace(hour=h, minute=m, second=0, microsecond=0)
    new_end = ev.start.replace(hour=end[0], minute=end[1]) if end else None
    return replace(ev, start=start, end=new_end if new_end and new_end > start else None, has_time=True)


def merge(events: list[Event], priorities: dict[str, int]) -> list[dict]:
    """Zwraca listę słowników (gotowych do JSON). To samo wydarzenie z kilku źródeł
    (ta sama data i godzina oraz podobny tytuł) łączymy w jedno, z linkami do wszystkich źródeł."""
    ordered = sorted((fill_time(e) for e in events), key=lambda e: -priorities.get(e.source, 0))
    groups: list[list[Event]] = []
    for ev in ordered:
        for group in groups:
            lead = group[0]
            same_day = lead.start.date() == ev.start.date()
            same_time = (not lead.has_time or not ev.has_time) or lead.start == ev.start
            if same_day and same_time and lead.city == ev.city and _similar(lead.title, ev.title):
                group.append(ev)
                break
            if _related(lead, ev):
                group.append(ev)
                break
        else:
            groups.append([ev])

    merged = []
    for group in groups:
        lead = group[0]
        out = lead.to_dict()
        for field in ("venue", "address", "district", "image", "price", "ticket_url", "end"):
            if not out.get(field):
                out[field] = next((e.to_dict()[field] for e in group[1:] if e.to_dict()[field]), None)
        if out["free"] is None:
            out["free"] = next((e.free for e in group[1:] if e.free is not None), None)
        if len(lead.description) < 60:
            out["description"] = max((e.description for e in group), key=len)
        if not lead.has_time:
            timed = next((e for e in group[1:] if e.has_time), None)
            if timed:
                out["start"], out["has_time"] = timed.start.isoformat(), True
        if any(not _similar(lead.title, e.title) for e in group[1:]):
            # połączone mimo różnych tytułów: pokazujemy najbardziej szczegółowy (z miejscem), id zostaje po liderze
            out["title"] = max((e.title for e in group), key=len)
        out["id"] = lead.id
        out["sources"] = [{"key": e.source, "url": e.url} for e in group]
        out.pop("source", None)
        out.pop("url", None)
        out["url"] = lead.url
        merged.append(out)
    merged.sort(key=lambda d: (d["start"], d["title"]))
    return merged


# --- .ics --------------------------------------------------------------------

def _esc(text: str) -> str:
    return text.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    raw = line.encode("utf-8")
    if len(raw) <= 74:
        return line
    parts, cur = [], b""
    for ch in line:
        b = ch.encode("utf-8")
        if len(cur) + len(b) > 73:
            parts.append(cur.decode("utf-8"))
            cur = b
        else:
            cur += b
    parts.append(cur.decode("utf-8"))
    return "\r\n ".join(parts)


def to_ics(events: list[dict], now: datetime) -> str:
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Rybnik Wydarzenia//PL", "CALSCALE:GREGORIAN",
             "X-WR-CALNAME:Wydarzenia w Rybniku", "X-WR-TIMEZONE:Europe/Warsaw"]
    for ev in events:
        start = datetime.fromisoformat(ev["start"])
        end = datetime.fromisoformat(ev["end"]) if ev.get("end") else None
        lines += ["BEGIN:VEVENT", f"UID:{ev['id']}@rybnik-wydarzenia", f"DTSTAMP:{stamp}"]
        if ev["has_time"]:
            end = end or start.replace(hour=min(start.hour + 2, 23))
            lines += [f"DTSTART:{start.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}", f"DTEND:{end.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"]
        else:
            lines.append(f"DTSTART;VALUE=DATE:{start:%Y%m%d}")
        lines.append(f"SUMMARY:{_esc(ev['title'])}")
        place = ", ".join(x for x in (ev.get("venue"), ev.get("address")) if x)
        if place:
            lines.append(f"LOCATION:{_esc(place)}")
        lines.append(f"URL:{ev['url']}")
        lines.append(f"DESCRIPTION:{_esc((ev.get('description') or '')[:300])}")
        lines.append("END:VEVENT")
    lines.append("END:VCALENDAR")
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"


def merge_courses(courses: list[Course], priorities: dict[str, int]) -> list[dict]:
    """Te same zajęcia z kilku źródeł (ten sam organizator, miasto i podobny tytuł) łączymy w jedne."""
    ordered = sorted(courses, key=lambda c: -priorities.get(c.source, 0))
    groups: list[list[Course]] = []
    for c in ordered:
        for g in groups:
            lead = g[0]
            if lead.city == c.city and _similar(lead.provider, c.provider) and _similar(lead.title, c.title):
                g.append(c)
                break
        else:
            groups.append([c])
    merged = []
    for g in groups:
        out = g[0].to_dict()
        for field in ("venue", "address", "district", "price", "instructor", "age_label", "signup_url"):
            if not out.get(field):
                out[field] = next((getattr(c, field) for c in g[1:] if getattr(c, field)), None)
        if out["age_min"] is None and out["age_max"] is None:
            donor = next((c for c in g[1:] if c.age_min is not None or c.age_max is not None), None)
            if donor:
                out["age_min"], out["age_max"], out["age_label"] = donor.age_min, donor.age_max, donor.age_label
        if out["age_min"] is None and out["age_max"] is None:  # wiek bywa tylko w opisie
            found = age_from_text(out["title"], *(c.description for c in g))
            if found:
                out["age_min"], out["age_max"], out["age_label"] = found.min_m, found.max_m, found.label
        if not out["schedule"]:
            out["schedule"] = next((c.schedule for c in g[1:] if c.schedule), [])
        if any(c.multisport for c in g):
            out["multisport"] = True
        out["unconfirmed"] = all(c.unconfirmed for c in g)  # wystarczy jedno źródło, które potwierdza zajęcia
        if not out["turns"]:  # terminy turnusów ze źródła dopisanego ręcznie uzupełniają pojedynczą datę z serwisu zapisów
            donor = next((c for c in g[1:] if c.turns), None)
            if donor:
                out["turns"] = donor.turns
                out["starts"] = out["starts"] if out["starts"] and out["starts"] <= donor.turns[0]["start"] else donor.turns[0]["start"]
                out["ends"] = max(out["ends"] or "", max(t["end"] for t in donor.turns))
        for field in ("schedule_text", "description", "note"):
            if not out.get(field):
                out[field] = next((getattr(c, field) for c in g[1:] if getattr(c, field)), "" if field == "description" else None)
        set_price_fields(out)  # cena mogła dojść ze źródła o niższym priorytecie
        out["sources"] = [{"key": c.source, "url": c.url} for c in g]
        out.pop("source", None)
        merged.append(out)
    merged.sort(key=lambda d: (d["city"] != "Rybnik", d["categories"][0] if d["categories"] else "", d["title"]))
    return merged
