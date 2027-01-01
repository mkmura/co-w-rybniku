"""Skleja stronę w jeden plik HTML (CSS, JS, dane i fonty w środku), do podglądu na telefonie.

    python tools/make_preview.py wyjście.html [katalog_z_plikami_json]

Bez drugiego argumentu bierze dane z site/ (np. przykładowe z tools/make_sample.py); z drugim, np. z katalogu
złożonego przez `python -m scraper.run --offline`, pokazuje prawdziwe dane.
"""
from __future__ import annotations

import base64
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "site"


def main() -> None:
    out = Path(sys.argv[1])
    data_dir = Path(sys.argv[2]) if len(sys.argv) > 2 else SITE
    html = (SITE / "index.html").read_text(encoding="utf-8")
    css = (SITE / "style.css").read_text(encoding="utf-8")
    js = (SITE / "app.js").read_text(encoding="utf-8")
    data = (data_dir / "events.json").read_text(encoding="utf-8").replace("</", "<\\/")
    courses = (data_dir / "courses.json").read_text(encoding="utf-8").replace("</", "<\\/")
    zjs = (SITE / "zajecia.js").read_text(encoding="utf-8")
    pjs = (SITE / "polkolonie.js").read_text(encoding="utf-8")
    ujs = (SITE / "urodziny.js").read_text(encoding="utf-8")
    fjs = (SITE / "preferowane.js").read_text(encoding="utf-8")
    mjs = (SITE / "miejsca.js").read_text(encoding="utf-8")
    bdays = (data_dir / "birthdays.json").read_text(encoding="utf-8").replace("</", "<\\/")
    places = (data_dir / "places.json").read_text(encoding="utf-8").replace("</", "<\\/")

    def inline_font(m: re.Match[str]) -> str:
        blob = base64.b64encode((SITE / m.group(1)).read_bytes()).decode()
        return f"url(data:font/woff2;base64,{blob})"

    css = re.sub(r"url\((fonts/[^)]+\.woff2)\)", inline_font, css)
    html = re.sub(r'\s*<link rel="preload"[^>]*>', "", html)
    html = html.replace('<link rel="stylesheet" href="style.css">', f"<style>{css}</style>")
    html = html.replace('<link rel="alternate" type="text/calendar" title="Wydarzenia w Rybniku" href="rybnik.ics">', "")
    html = html.replace(
        '<script src="zajecia.js"></script>\n  <script src="polkolonie.js"></script>\n  <script src="urodziny.js"></script>\n  <script src="miejsca.js"></script>\n  <script src="preferowane.js"></script>\n  <script src="app.js"></script>',
        f'<script type="application/json" id="events-data">{data}</script>\n'
        f'<script type="application/json" id="courses-data">{courses}</script>\n'
        f'<script type="application/json" id="birthdays-data">{bdays}</script>\n'
        f'<script type="application/json" id="places-data">{places}</script>\n'
        f'<script>{zjs}</script>\n<script>{pjs}</script>\n<script>{ujs}</script>\n<script>{mjs}</script>\n<script>{fjs}</script>\n<script>{js}</script>',
    )
    html = html.replace('<a href="rybnik.ics">Subskrybuj cały kalendarz (.ics)</a>. Wklej ten adres do Google Kalendarza albo kalendarza w telefonie, a nowe wydarzenia dojdą same.', "W wersji opublikowanej jest tu link do kalendarza .ics, który można dodać do Google Kalendarza albo telefonu.")
    meta = ('<meta name="claude:search" content="Podgląd strony z kalendarzem wydarzeń w Rybniku i okolicach. '
            'Lista i widok miesięczny, filtr wydarzeń za darmo, kategorie, dzielnice i dodawanie do kalendarza. '
            'Zawiera dane przykładowe, wygląd jak rozkład jazdy.">')
    html = re.sub(r"(</title>)", r"\1\n  " + meta, html, count=1)
    out.write_text(html, encoding="utf-8")
    print(f"{out}: {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
