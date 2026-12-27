"""Klient API Statistics (JSON-stat 2.0) i parser odpowiedzi."""
import time

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
EU_COUNTRIES = [
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "EL", "ES", "FI", "FR", "HR", "HU",
    "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK",
]
GEOS = ["EU27_2020", *EU_COUNTRIES]


def fetch(dataset, params, session=None, retries=3, pause=2.0):
    """Zwraca JSON. Ponawia przy błędach sieci, 429 i 5xx."""
    session = session or requests.Session()
    query = {"format": "JSON", "lang": "EN", **params}
    for attempt in range(1, retries + 1):
        try:
            r = session.get(f"{BASE}/{dataset}", params=query, timeout=120)
            if r.status_code == 200:
                js = r.json()
                if "id" not in js:  # np. odpowiedź o przetwarzaniu asynchronicznym
                    raise RuntimeError(f"{dataset}: brak danych w odpowiedzi: {str(js)[:200]}")
                return js
            if r.status_code != 429 and r.status_code < 500:
                raise RuntimeError(f"{dataset}: HTTP {r.status_code}: {r.text[:200]}")
            error = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            error = str(e)
        if attempt < retries:
            time.sleep(pause * attempt)
    raise RuntimeError(f"{dataset}: {error} po {retries} próbach")


def parse(js):
    """JSON-stat -> lista słowników: po jednym na obserwację z wartością."""
    ids, sizes = js["id"], js["size"]
    codes = []
    for dim in ids:
        index = js["dimension"][dim]["category"]["index"]
        codes.append(index if isinstance(index, list) else sorted(index, key=index.get))
    values = js.get("value", {})
    if isinstance(values, list):
        values = {str(i): v for i, v in enumerate(values)}
    status = js.get("status", {})
    rows = []
    for key, value in values.items():
        if value is None:
            continue
        pos, row = int(key), {}
        # spłaszczony indeks: ostatni wymiar zmienia się najszybciej
        for dim, size, cat in zip(reversed(ids), reversed(sizes), reversed(codes)):
            pos, i = divmod(pos, size)
            row[dim] = cat[i]
        row["value"] = float(value)
        row["status"] = status.get(key, "") if isinstance(status, dict) else ""
        rows.append(row)
    return rows
