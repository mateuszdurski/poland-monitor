"""Etap 0, krok 2c: dzietność, czy jest agregat EU27 do 2024 r.
Uruchom: python scripts/stage0/probe3.py
"""
import json
import time

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
EU27 = ["AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "EL", "HU", "IE",
        "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE"]


def get(ds, **p):
    r = requests.get(f"{BASE}/{ds}", params={"format": "JSON", "lang": "EN", **p}, timeout=180)
    try:
        js = r.json()
    except ValueError:
        js = None
    return r.status_code, js


def keys_of(cat):
    idx = cat.get("index", {})
    return list(idx) if isinstance(idx, list) else sorted(idx, key=idx.get)


def grid(js):
    """Zwraca {geo: {okres: wartość}} dla zapytania, w którym poza geo i time wszystko ma 1 wartość."""
    ids, size = js["id"], js["size"]
    geos = keys_of(js["dimension"]["geo"]["category"])
    times = keys_of(js["dimension"]["time"]["category"])
    gi, ti = ids.index("geo"), ids.index("time")
    stride = 1
    strides = {}
    for d, s in reversed(list(zip(ids, size))):
        strides[d] = stride
        stride *= s
    vals = js.get("value", {})
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    out = {}
    for g, gpos in zip(geos, range(len(geos))):
        for t, tpos in zip(times, range(len(times))):
            k = str(gpos * strides["geo"] + tpos * strides["time"])
            if k in vals:
                out.setdefault(g, {})[t] = vals[k]
    return out


def main():
    print("=== demo_find TOTFERRT: kraje UE27 i agregaty, 2021-2025 ===")
    code, js = get("demo_find", indic_de="TOTFERRT", sinceTimePeriod="2021",
                   geo=EU27 + ["EU27_2020", "EU28", "EU", "EA20", "EA21", "EA"])
    print("HTTP", code)
    if isinstance(js, dict) and "id" in js:
        g = grid(js)
        for geo in EU27 + ["EU27_2020", "EU28", "EU", "EA20", "EA21", "EA"]:
            print(f"  {geo:10s}", g.get(geo, "brak"))
    else:
        print(json.dumps(js)[:300] if js else "")

    print("\n=== tps00199 (kandydat na zastępstwo) ===")
    for geo in ("PL", "EU27_2020"):
        code, js = get("tps00199", geo=geo, sinceTimePeriod="2015")
        print(geo, "HTTP", code)
        if isinstance(js, dict) and "id" in js:
            print("  wymiary:", {d: s for d, s in zip(js["id"], js["size"])})
            for d in js["id"]:
                if d not in ("time", "geo", "freq"):
                    cat = js["dimension"][d]["category"]
                    lab = cat.get("label", {})
                    print(f"  {d}:", "; ".join(f"{k}={lab.get(k, '')[:40]}" for k in keys_of(cat)[:8]))
            t = keys_of(js["dimension"]["time"]["category"])
            print("  okresy:", t, "wartości:", js.get("value"))
        else:
            print("  ", json.dumps(js)[:300] if js else "")
        time.sleep(0.4)


if __name__ == "__main__":
    main()