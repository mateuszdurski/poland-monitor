"""Etap 0: uruchamia zapytanie testowe dla każdego wiersza config/indicators.csv.

Uruchom z katalogu głównego repo:  python scripts/stage0/verify_catalog.py
Wynik: tabela OK/ERR w konsoli oraz data/stage0/verify_catalog.csv.
Kod wyjścia 1, jeśli jakiekolwiek zapytanie się nie powiodło.
"""
import csv
import json
import sys
import time
from pathlib import Path

import requests

CATALOG = Path("config/indicators.csv")
REPORT = Path("data/stage0/verify_catalog.csv")
ES = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
BDL = "https://bdl.stat.gov.pl/api/v1"
NATIONAL_GEOS = ["PL", "EU27_2020"]
REGIONAL_GEOS = ["PL21", "PL9"]  # Małopolskie i całe Mazowieckie (NUTS1)


def keys_of(cat):
    idx = cat.get("index", {})
    return list(idx) if isinstance(idx, list) else sorted(idx, key=idx.get)


def es_series(dataset, geo, filters):
    r = requests.get(f"{ES}/{dataset}", params={"format": "JSON", "lang": "EN", "geo": geo, **filters}, timeout=180)
    try:
        js = r.json()
    except ValueError:
        return None, f"HTTP {r.status_code}: odpowiedź nie jest JSON"
    if r.status_code != 200 or "id" not in js:
        return None, f"HTTP {r.status_code} {json.dumps(js)[:150]}"
    multi = {d: s for d, s in zip(js["id"], js["size"]) if s > 1 and d != "time"}
    if multi:
        return None, f"niejednoznaczne wymiary: {multi}"
    t = keys_of(js["dimension"]["time"]["category"])
    vals = js.get("value", {})
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    if not vals:
        return None, "brak wartości"
    return {t[int(k)]: v for k, v in vals.items()}, None


def es_check(label, dataset, filters, geos):
    out = []
    for geo in geos:
        s, err = es_series(dataset, geo, filters)
        if s:
            ks = sorted(s)
            out.append((label, dataset, geo, "OK", f"{ks[0]}..{ks[-1]} n={len(ks)}"))
        else:
            out.append((label, dataset, geo, "ERR", err))
        time.sleep(0.4)
    return out


def bdl_check(label, ref, levels):
    vid = ref.split(":", 1)[1]
    out = []
    for lv in levels:
        r = requests.get(f"{BDL}/data/by-variable/{vid}",
                         params={"format": "json", "unit-level": lv, "page-size": 30}, timeout=60)
        time.sleep(0.4)
        res = r.json().get("results", []) if r.ok else []
        if res and res[0].get("values"):
            years = sorted(v["year"] for v in res[0]["values"])
            out.append((label, ref, f"BDL poziom {lv}", "OK", f"jednostek={len(res)} {years[0]}..{years[-1]}"))
        else:
            out.append((label, ref, f"BDL poziom {lv}", "ERR", f"HTTP {r.status_code}, brak danych"))
    return out


def load(raw):
    return json.loads(raw) if raw else {}


def main():
    rows = list(csv.DictReader(CATALOG.open(encoding="utf-8")))
    results = []
    for r in rows:
        iid = r["indicator_id"]
        if r["source"] == "BDL":
            results += bdl_check(f"{iid} [krajowy]", r["dataset"], load(r["filters"]).get("unit_levels", [0]))
        else:
            results += es_check(f"{iid} [główny]", r["dataset"], load(r["filters"]), NATIONAL_GEOS)
        if r["dataset_y"]:
            results += es_check(f"{iid} [roczny]", r["dataset_y"], load(r["filters_y"]), NATIONAL_GEOS)
        if r["regional_dataset"]:
            if r["regional_source"] == "BDL":
                results += bdl_check(f"{iid} [regiony]", r["regional_dataset"], load(r["regional_filters"]).get("unit_levels", [2]))
            else:
                results += es_check(f"{iid} [regiony]", r["regional_dataset"], load(r["regional_filters"]), REGIONAL_GEOS)
    for label, ds, geo, status, info in results:
        print(f"{status:3s} {label:42s} {ds:18s} {geo:14s} {info}")
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    with REPORT.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label", "dataset", "geo", "status", "info"])
        w.writerows(results)
    bad = [x for x in results if x[3] != "OK"]
    print(f"\nZapytań: {len(results)}, błędów: {len(bad)}. Raport: {REPORT}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
