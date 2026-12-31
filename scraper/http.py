"""Grzeczny klient HTTP: identyfikuje się, ponawia próby i nie młóci serwerów."""
from __future__ import annotations

import json
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# Nagłówki HTTP muszą być ASCII: polska litera w User-Agent psuje każde zapytanie (UnicodeEncodeError).
USER_AGENT = (
    "RybnikWydarzeniaBot/1.0 (+aggregator of events in Rybnik, Poland; "
    "reads public calendars, a few requests per day)"
)
TIMEOUT = 25
PAUSE = 0.4  # sekundy przerwy między zapytaniami do jednego serwisu

_session: requests.Session | None = None


def session() -> requests.Session:
    global _session
    if _session is None:
        s = requests.Session()
        retry = Retry(total=3, backoff_factor=1.5, status_forcelist=(429, 500, 502, 503, 504), allowed_methods=("GET",))
        s.mount("https://", HTTPAdapter(max_retries=retry))
        s.mount("http://", HTTPAdapter(max_retries=retry))
        s.headers.update({"User-Agent": USER_AGENT, "Accept-Language": "pl,en;q=0.5"})
        _session = s
    return _session


def get(url: str, **kwargs) -> requests.Response:
    time.sleep(PAUSE)
    resp = session().get(url, timeout=TIMEOUT, **kwargs)
    resp.raise_for_status()
    if resp.encoding is None or resp.encoding.lower() == "iso-8859-1":
        resp.encoding = resp.apparent_encoding or "utf-8"
    return resp


def get_text(url: str, **kwargs) -> str:
    return get(url, **kwargs).text


def get_json(url: str, **kwargs):
    # Niektóre serwisy (np. rybnik.eu/json) oddają JSON z nagłówkiem text/html.
    resp = get(url, **kwargs)
    try:
        return json.loads(resp.content.decode("utf-8-sig"))
    except ValueError as exc:
        # Gdy serwis zamiast JSON-a oddaje stronę blokady albo błąd, log w Actions pokazuje, co przyszło.
        head = " ".join(resp.text[:200].split())
        raise RuntimeError(
            f"{url}: odpowiedź nie jest JSON-em (HTTP {resp.status_code}, {resp.headers.get('Content-Type')}, {len(resp.content)} B): {head!r}"
        ) from exc
