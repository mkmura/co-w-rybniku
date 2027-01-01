"""Składa czytelną listę źródeł (ZRODLA.md) z data/sources_registry.json.

    python tools/render_registry.py [wyjście.md]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SECTION_TITLES = {"wydarzenia": "Wydarzenia", "zajęcia": "Zajęcia stałe", "półkolonie": "Półkolonie", "urodziny": "Urodzinki", "miejsca": "Miejsca na wycieczki"}
ORDER = ["auto", "reczne", "do_zrobienia", "obrazki", "zablokowane", "nie_znaleziono", "odlozone"]


def render(registry: dict) -> str:
    labels = registry["statuses"]
    sources = registry["sources"]
    out = [
        "# Źródła, które sprawdziliśmy",
        "",
        f"Stan na {registry['updated']}. Plik jest składany z `data/sources_registry.json` (`python tools/render_registry.py`), "
        "więc nowe źródło dopisuj w JSON-ie, a nie tutaj.",
        "",
        "Co znaczą statusy:",
        "",
    ]
    out += [f"- **{labels[k]}**" for k in ORDER if k in labels]
    out += ["", "Strony ze znakiem „obserwujemy” sprawdza raz w tygodniu `tools/watch_sources.py` (workflow `watch-sources.yml`). "
            "Gdy coś się zmieni, powstaje zgłoszenie w zakładce Issues na GitHubie.", ""]
    for section in registry["sections"]:
        group = [s for s in sources if s["section"] == section]
        if not group:
            continue
        out += [f"## {SECTION_TITLES.get(section, section)} ({len(group)})", ""]
        for status in ORDER:
            items = [s for s in group if s["status"] == status]
            if not items:
                continue
            out += [f"### {labels[status]} ({len(items)})", ""]
            for s in items:
                watch = "  Obserwujemy." if s["watch"] else ""
                out.append(f"- **{s['name']}**. {s['how']}{watch}")
                if s["notes"]:
                    out.append(f"  {s['notes']}")
                for u in s["urls"][:2]:
                    out.append(f"  {u}")
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def main() -> None:
    registry = json.loads((ROOT / "data" / "sources_registry.json").read_text(encoding="utf-8"))
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "ZRODLA.md"
    target.write_text(render(registry), encoding="utf-8")
    print(f"{target}: {len(registry['sources'])} źródeł")


if __name__ == "__main__":
    main()
