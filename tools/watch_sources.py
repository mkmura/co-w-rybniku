"""Cotygodniowy strażnik źródeł: sprawdza strony z data/sources_registry.json i zgłasza, co się zmieniło.

    python tools/watch_sources.py [--registry plik] [--state plik] [--report plik] [--offline-dir katalog]

Po co: część organizatorów (Klub Rodzica, Masterworks, Przygoda, Magma i inni) nie ma kalendarza, który da się czytać
programem, więc ich zajęcia i półkolonie wpisujemy ręcznie. Strażnik raz w tygodniu pobiera ich strony (grzecznie,
z nagłówkiem User-Agent) i porównuje z poprzednim tygodniem. Zapisuje w data/watch_state.json tylko skróty tekstu,
a nie treść cudzych stron. Raport trafia do zgłoszenia na GitHubie. Zabezpieczeń antybotowych nie obchodzimy:
strona, która odmawia, jest po prostu zgłaszana jako niedostępna.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

DAY_WORDS = re.compile(r"\b(poniedzia[łl]ek|wtorek|[śs]roda|czwartek|pi[ąa]tek|sobota|niedziela|pn|wt|śr|czw|cz|pt|sob|nd)\b", re.I)
TIME_RX = re.compile(r"\b(?:[01]?\d|2[0-3])[:.][0-5]\d\b")
MAX_SHOWN = 8


def _h(text: str, n: int = 12) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:n]


def fingerprint(body: bytes | str, content_type: str = "text/html", url: str = "") -> dict:
    """Skrót strony: nie trzymamy cudzej treści, tylko skróty linii i kilka liczb opisujących stronę."""
    is_pdf = "pdf" in content_type.lower() or url.lower().split("?")[0].endswith(".pdf") or (isinstance(body, bytes) and body[:5] == b"%PDF-")
    if is_pdf:
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        return {"kind": "pdf", "hash": hashlib.sha256(raw).hexdigest()[:16], "size": len(raw), "lines": [], "pdf_links": [], "times": 0, "days": 0, "readable": False, "title": ""}
    is_image = content_type.lower().startswith("image/") or url.lower().split("?")[0].endswith((".webp", ".png", ".jpg", ".jpeg", ".gif")) or (
        isinstance(body, bytes) and (body[:4] == b"RIFF" and body[8:12] == b"WEBP" or body[:8] == b"\x89PNG\r\n\x1a\n" or body[:3] == b"\xff\xd8\xff"))
    if is_image:  # plakat z cennikiem: liczy się każda zmiana pliku
        raw = body if isinstance(body, bytes) else body.encode("utf-8")
        return {"kind": "image", "hash": hashlib.sha256(raw).hexdigest()[:16], "size": len(raw), "lines": [], "pdf_links": [], "times": 0, "days": 0, "readable": False, "title": ""}
    html = body.decode("utf-8", errors="replace") if isinstance(body, bytes) else body
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    pdf_links = sorted({a["href"] for a in soup.find_all("a", href=True) if a["href"].lower().split("?")[0].endswith(".pdf")})
    for tag in soup(["script", "style", "noscript", "svg", "nav", "footer", "header", "form", "iframe"]):
        tag.decompose()
    for row in soup.find_all("tr"):  # wiersz tabeli (grafik) to jedna linia, a nie osobna linia na komórkę
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
        row.replace_with(soup.new_string(" | ".join(c for c in cells if c) + "\n"))
    text = soup.get_text("\n", strip=True)
    lines = [re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines()]
    lines = [ln for ln in lines if len(ln) >= 3]
    blob = "\n".join(lines)
    times = len(TIME_RX.findall(blob))
    days = len({m.group(1).lower() for m in DAY_WORDS.finditer(blob)})
    return {
        "kind": "html", "hash": _h(blob, 16), "size": len(blob), "lines": sorted({_h(ln, 8) for ln in lines}),
        "pdf_links": pdf_links, "times": times, "days": days,
        # grafik w tekście wygląda tak: kilka godzin i kilka różnych dni tygodnia
        "readable": times >= 6 and days >= 3, "title": title[:120], "_lines_text": lines,
    }


def compare(old: dict | None, new: dict | None, error: str | None) -> list[dict]:
    """Zwraca listę zdarzeń do raportu dla jednej strony. Pusta lista = bez zmian."""
    events: list[dict] = []
    if error:
        failures = (old or {}).get("failures", 0) + 1
        if failures == 1 or not (old or {}).get("error"):
            events.append({"type": "down", "text": f"strona nie odpowiada ({error})"})
        return events
    if new is None:
        return events
    if old is None or old.get("hash") is None:
        note = f", grafik wygląda na zwykły tekst ({new['times']} godzin, {new['days']} dni tygodnia)" if new.get("readable") else ""
        events.append({"type": "baseline", "text": f"pierwszy pomiar{note}"})
        return events
    if old.get("error"):
        events.append({"type": "up", "text": "strona znów odpowiada"})
    if old.get("hash") != new["hash"]:
        added: list[str] = []
        known = set(old.get("lines") or [])
        for ln in new.get("_lines_text", []):
            if _h(ln, 8) not in known:
                added.append(ln)
        removed = len(known - set(new.get("lines") or [])) if known else 0
        if new["kind"] == "pdf":
            events.append({"type": "changed", "text": f"plik PDF się zmienił (rozmiar {old.get('size')} → {new['size']} B)"})
        elif new["kind"] == "image":
            events.append({"type": "changed", "text": f"obrazek się zmienił (rozmiar {old.get('size')} → {new['size']} B), sprawdź, czy ceny na nim się nie zmieniły"})
        else:
            events.append({"type": "changed", "text": f"treść się zmieniła: {len(added)} nowych linii, {removed} usuniętych", "added": added[:MAX_SHOWN], "more": max(0, len(added) - MAX_SHOWN)})
    new_pdf = sorted(set(new.get("pdf_links") or []) - set(old.get("pdf_links") or []))
    if new_pdf:
        events.append({"type": "pdf", "text": "nowe pliki PDF na stronie", "added": new_pdf[:MAX_SHOWN]})
    if new.get("readable") and not old.get("readable"):
        events.append({"type": "readable", "text": f"grafik wygląda teraz na zwykły tekst ({new['times']} godzin, {new['days']} dni tygodnia). Można napisać źródło automatyczne"})
    return events


def render_report(rows: list[dict], today: str) -> str:
    """Raport w Markdownie. Pusty tekst = nic wartego zgłoszenia (pierwszy pomiar też jest zgłaszany raz)."""
    sections = {"changed": [], "pdf": [], "readable": [], "down": [], "up": [], "baseline": []}
    for row in rows:
        for ev in row["events"]:
            sections[ev["type"]].append((row, ev))
    if not any(sections.values()):
        return ""
    titles = [
        ("readable", "Grafik zrobił się czytelny"),
        ("changed", "Zmienione strony"),
        ("pdf", "Nowe pliki PDF"),
        ("down", "Strony, które przestały odpowiadać"),
        ("up", "Strony, które znów odpowiadają"),
        ("baseline", "Pierwszy pomiar (zapamiętane, bez porównania)"),
    ]
    out = [f"# Przegląd źródeł {today}", ""]
    for key, title in titles:
        items = sections[key]
        if not items:
            continue
        out += [f"## {title} ({len(items)})", ""]
        for row, ev in items:
            why = f" ({row['why']})" if row.get("why") else ""
            out.append(f"- **{row['source']}**{why}: {ev['text']}  \n  {row['url']}")
            for ln in ev.get("added", []):
                out.append(f"  - `{ln[:160]}`")
            if ev.get("more"):
                out.append(f"  - …i jeszcze {ev['more']}")
        out.append("")
    out += ["Co dalej: zajrzyj do zmienionych stron i popraw wpisy w `data/courses.json` albo `data/manual.json`. "
            "Gdy grafik robi się czytelny, daj znać, to napiszę automatyczne źródło.", ""]
    return "\n".join(out)


def targets(registry: dict) -> list[dict]:
    seen, out = set(), []
    for src in registry["sources"]:
        for w in src.get("watch", []):
            if w["url"] in seen:
                continue
            seen.add(w["url"])
            out.append({"source": src["name"], "id": src["id"], "url": w["url"], "why": w.get("why", ""), "type": w.get("type")})
    return out


def fetch(url: str) -> tuple[bytes, str]:
    from scraper import http
    resp = http.get(url)
    return resp.content, resp.headers.get("Content-Type", "")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--registry", default=str(ROOT / "data" / "sources_registry.json"))
    ap.add_argument("--state", default=str(ROOT / "data" / "watch_state.json"))
    ap.add_argument("--report", default=str(ROOT / "watch_report.md"))
    ap.add_argument("--offline-dir", help="zamiast sieci: pliki <sha1(url)>.html z tego katalogu (do prób)")
    args = ap.parse_args(argv)

    registry = json.loads(Path(args.registry).read_text(encoding="utf-8"))
    state_path = Path(args.state)
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    rows, new_state = [], {}

    for t in targets(registry):
        old = state.get(t["url"])
        err, fp = None, None
        try:
            if args.offline_dir:
                path = Path(args.offline_dir) / f"{_h(t['url'], 16)}.html"
                body, ctype = (path.read_bytes(), "text/html") if path.exists() else (None, "")
                if body is None:
                    raise RuntimeError("brak pliku próbnego")
            else:
                body, ctype = fetch(t["url"])
            fp = fingerprint(body, ctype, t["url"])
        except Exception as exc:  # noqa: BLE001 – strażnik ma przeżyć każdą stronę
            err = f"{type(exc).__name__}: {str(exc)[:120]}"
        events = compare(old, fp, err)
        if fp:
            entry = {k: v for k, v in fp.items() if k != "_lines_text"}
            entry.update(checked=now, failures=0, error=None, changed=now if (not old or old.get("hash") != fp["hash"]) else old.get("changed", now))
        else:  # zostawiamy ostatni dobry pomiar, dopisujemy błąd
            entry = dict(old or {})
            entry.update(checked=now, failures=(old or {}).get("failures", 0) + 1, error=err)
        new_state[t["url"]] = entry
        rows.append({**t, "events": events})
        mark = "błąd" if err else ("zmiana" if any(e["type"] in ("changed", "pdf", "readable") for e in events) else "bez zmian")
        print(f"[{t['id']}] {t['url']} -> {mark}{': ' + err if err else ''}")

    report = render_report(rows, now)
    state_path.write_text(json.dumps(new_state, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    report_path = Path(args.report)
    if report:
        report_path.write_text(report, encoding="utf-8")
        print(f"Raport: {report_path} ({len(report.splitlines())} linii)")
    else:
        report_path.unlink(missing_ok=True)
        print("Bez zmian, raportu nie ma.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
