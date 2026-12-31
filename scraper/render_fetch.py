"""Pobiera strony, których treść ładuje skrypt (np. harmonogram z ActiveNow), przeglądarką bez ekranu.

    python -m scraper.render_fetch            # odświeża strony starsze niż 20 godzin
    python -m scraper.render_fetch --force    # odświeża wszystkie
    python -m scraper.render_fetch --only lionki

Strona z filtrem (zapisy Duda Sport mają filtr „Miejsce”) może mieć w konfiguracji "filter": {"button": "Miejsce", "options": [...]}.
Wtedy dla każdej wartości filtra zapisujemy osobny kawałek tekstu, poprzedzony linią „=== MIEJSCE: … ===”.

Lista stron: data/rendered_pages.json. Wynik (tekst widoczny na stronie) ląduje w data/raw/rendered/<klucz>.txt
z nagłówkiem „# pobrano: …”. Nowy tekst zapisujemy tylko wtedy, gdy parser rozpozna w nim harmonogram,
więc strona z błędem albo ze zmienionym układem nie nadpisze ostatnich dobrych danych."""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import activenow
from .http import USER_AGENT
from .model import TZ

ROOT = Path(__file__).resolve().parents[1]
MAX_AGE = timedelta(hours=20)  # harmonogramy zmieniają się rzadko: nie ładujemy cudzych stron przy każdym uruchomieniu
TIMEOUT_MS = 45_000
PARSERS = {"activenow": lambda text: bool(activenow.parse_groups(text))}


def is_fresh(existing: str | None, now: datetime) -> bool:
    stamp = activenow.fetched_at(existing or "")
    if not stamp:
        return False
    try:
        return now - datetime.fromisoformat(stamp) < MAX_AGE
    except ValueError:
        return False


def _page_text(page) -> str:
    """Tekst strony razem z ramkami iframe (widżet zapisów bywa osadzony w ramce)."""
    parts = [page.inner_text("body")]
    for frame in page.frames[1:]:
        try:
            parts.append(frame.inner_text("body"))
        except Exception:  # noqa: BLE001 – ramka mogła zniknąć albo być pusta
            pass
    return "\n".join(parts)


def _set_checkbox(page, option: str, button: str, on: bool) -> None:
    """Zaznacza (albo odznacza) pole filtra. Lista rozwija się przyciskiem, ale po zaznaczeniu zostaje otwarta."""
    box = page.get_by_role("checkbox", name=option, exact=True)
    if not box.is_visible():
        page.get_by_role("button", name=re.compile(rf"^{re.escape(button)}\b")).first.click()
    try:
        box.check(timeout=5000) if on else box.uncheck(timeout=5000)
    except Exception:  # noqa: BLE001 – pole bywa ukryte pod własną grafiką, wtedy klikamy jego podpis
        page.get_by_text(option, exact=True).first.click()


def _filtered_text(page, flt: dict) -> str:
    """Tekst strony osobno dla każdej wartości filtra, np. dla każdego basenu."""
    parts = []
    for option in flt["options"]:
        _set_checkbox(page, option, flt["button"], True)
        # po zastosowaniu filtra strona pokazuje podpis „Miejsce: Rybnik Yntka”
        page.wait_for_function("(label) => document.body.innerText.toLowerCase().includes(label.toLowerCase())", arg=f"{flt['button']}: {option}", timeout=10_000)
        page.wait_for_timeout(500)
        parts.append(f"=== MIEJSCE: {option} ===\n{_page_text(page)}")
        _set_checkbox(page, option, flt["button"], False)
        page.wait_for_function("(label) => !document.body.innerText.toLowerCase().includes(label.toLowerCase())", arg=f"{flt['button']}: {option}", timeout=10_000)
    return "\n".join(parts)


def render(url: str, wait: str, chrome_path: str | None = None, flt: dict | None = None) -> str:
    """Tekst widoczny na stronie po załadowaniu skryptów. Czeka, aż pojawi się wzorzec `wait`, ale nie dłużej niż TIMEOUT_MS.
    Z `flt` zwraca tekst osobno dla każdej wartości filtra (patrz _filtered_text)."""
    from playwright.sync_api import sync_playwright

    pattern = re.compile(wait)
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome_path, args=["--no-sandbox"]) if chrome_path else p.chromium.launch()
        try:
            page = browser.new_page(locale="pl-PL", user_agent=USER_AGENT, viewport={"width": 1280, "height": 900})
            page.goto(url, wait_until="domcontentloaded", timeout=TIMEOUT_MS)
            deadline = time.monotonic() + TIMEOUT_MS / 1000
            while True:
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")  # widżety często ładują się dopiero po przewinięciu
                text = _page_text(page)
                if pattern.search(text) or time.monotonic() > deadline:
                    return _filtered_text(page, flt) if flt and pattern.search(text) else text  # parser oceni, czy to harmonogram
                page.wait_for_timeout(700)
        finally:
            browser.close()


def refresh(page_cfg: dict, out_dir: Path, now: datetime, force: bool = False, fetcher=render) -> str:
    """Zwraca: 'ok', 'swieze' (nie trzeba było), 'odrzucone' (strona bez harmonogramu) albo 'blad'."""
    path = out_dir / f"{page_cfg['key']}.txt"
    existing = path.read_text(encoding="utf-8") if path.exists() else None
    if not force and is_fresh(existing, now):
        return "swieze"
    try:
        flt = page_cfg.get("filter")
        text = fetcher(page_cfg["url"], page_cfg["wait"], flt=flt) if flt else fetcher(page_cfg["url"], page_cfg["wait"])
    except Exception as exc:  # noqa: BLE001
        print(f"::warning::[{page_cfg['key']}] nie udało się wyrenderować strony: {type(exc).__name__}: {str(exc)[:200]}")
        return "blad"
    flt = page_cfg.get("filter")
    if not PARSERS[page_cfg["parser"]](text) or (flt and activenow.places_in(text) != set(flt["options"])):
        print(f"::warning::[{page_cfg['key']}] na stronie nie widać harmonogramu, zostawiam poprzednie dane")
        return "odrzucone"
    out_dir.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# pobrano: {now.isoformat(timespec='minutes')}\n{text}", encoding="utf-8")
    return "ok"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    args = ap.parse_args(argv)
    data = Path(args.data_dir)
    pages = json.loads((data / "rendered_pages.json").read_text(encoding="utf-8"))
    now = datetime.now(TZ)
    for cfg in pages:
        if args.only and cfg["key"] != args.only:
            continue
        print(f"[{cfg['key']}] {refresh(cfg, data / 'raw' / 'rendered', now, args.force)}")
    return 0  # brak świeżych danych nie zatrzymuje budowania strony: używamy ostatnich dobrych


if __name__ == "__main__":
    sys.exit(main())
