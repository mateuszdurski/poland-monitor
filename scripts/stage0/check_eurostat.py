"""Etap 0, krok 1: weryfikacja kandydatów datasetów Eurostat.
Uruchom: python scripts/stage0/check_eurostat.py
Wynik: data/stage0/eurostat_report.json oraz podsumowanie w konsoli.
"""
import json
import time
from pathlib import Path

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"

# wskaźnik -> (dataset, filtr geo do testu)
COUNTRY = {
    "pkb_wzrost": "namq_10_gdp",
    "pkb_per_capita": "nama_10_pc",
    "pkb_per_capita_alt": "tec00114",
    "pkb_nominalny_q": "namq_10_gdp",
    "pkb_nominalny_y": "nama_10_gdp",
    "inflacja_hicp": "prc_hicp_manr",
    "produkcja_przem": "sts_inpr_m",
    "dlug_pkb": "gov_10q_ggdebt",
    "deficyt_y": "gov_10dd_edpt1",
    "deficyt_q": "gov_10q_ggnfa",
    "dochody_wydatki_y": "gov_10a_main",
    "podatki": "gov_10a_taxag",
    "bezrobocie": "une_rt_m",
    "zatrudnienie_q": "lfsi_emp_q",
    "zatrudnienie_y": "lfsi_emp_a",
    "ludnosc": "demo_pjan",
    "dzietnosc": "demo_find",
    "dlugosc_zycia": "demo_mlexpec",
    "migracja": "demo_gind",
    "arope": "ilc_peps01n",
    "gini": "ilc_di12",
    "wyzsze_wyksztalcenie": "edat_lfse_03",
}
REGIONAL = {
    "r_ludnosc": "demo_r_d2jan",
    "r_dzietnosc": "demo_r_frate2",
    "r_dlugosc_zycia": "demo_r_mlifexp",
    "r_bezrobocie": "lfst_r_lfu3rt",
    "r_pkb": "nama_10r_2gdp",
    "r_zatrudnienie": "lfst_r_lfe2emprt",
}


def fetch(dataset, **params):
    p = {"format": "JSON", "lang": "EN", **params}
    r = requests.get(f"{BASE}/{dataset}", params=p, timeout=120)
    return r.status_code, (r.json() if r.headers.get("content-type", "").startswith("application/json") else r.text[:300])


def dims(js):
    out = {}
    for d in js["id"]:
        cat = js["dimension"][d]["category"]
        idx = cat.get("index", {})
        keys = list(idx) if isinstance(idx, list) else sorted(idx, key=idx.get)
        labels = cat.get("label", {})
        out[d] = {"n": len(keys), "values": {k: labels.get(k, "") for k in keys[:25]}}
    return out


def check(dataset, geo):
    res = {"dataset": dataset, "geo_test": geo}
    # 1) struktura: ostatni okres dla geo
    code, js = fetch(dataset, geo=geo, lastTimePeriod=1)
    res["http_last"] = code
    if code != 200 or not isinstance(js, dict) or "id" not in js:
        res["error"] = js if isinstance(js, str) else json.dumps(js)[:300]
        return res
    res["dimensions"] = dims(js)
    res["last_period"] = res["dimensions"].get("time", {}).get("values")
    res["updated"] = js.get("updated")
    # 2) początek historii dla geo (bez filtra czasu)
    code, js2 = fetch(dataset, geo=geo)
    res["http_full"] = code
    if code == 200 and isinstance(js2, dict) and "id" in js2:
        t = js2["dimension"]["time"]["category"]["index"]
        t = list(t) if isinstance(t, list) else sorted(t, key=t.get)
        res["first_period"], res["last_period_full"], res["n_periods"] = t[0], t[-1], len(t)
    else:
        res["full_error"] = js2 if isinstance(js2, str) else json.dumps(js2)[:300]
    # 3) EU27
    if geo == "PL":
        code, js3 = fetch(dataset, geo="EU27_2020", lastTimePeriod=1)
        res["eu27_http"] = code
        res["eu27_ok"] = code == 200 and isinstance(js3, dict) and "id" in js3
    return res


def main():
    out = {"country": {}, "regional": {}}
    for name, ds in COUNTRY.items():
        print(f"[PL] {name:24s} {ds} ...", end=" ", flush=True)
        out["country"][name] = check(ds, "PL")
        r = out["country"][name]
        print(r.get("http_last"), r.get("first_period", "-"), r.get("last_period_full", "-"), "EU27:", r.get("eu27_ok"))
        time.sleep(0.5)
    for name, ds in REGIONAL.items():
        print(f"[NUTS2] {name:20s} {ds} ...", end=" ", flush=True)
        out["regional"][name] = check(ds, "PL92")  # Mazowiecki regionalny, test obecności NUTS2
        r = out["regional"][name]
        print(r.get("http_last"), r.get("first_period", "-"), r.get("last_period_full", "-"))
        time.sleep(0.5)
    p = Path("data/stage0")
    p.mkdir(parents=True, exist_ok=True)
    (p / "eurostat_report.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\nZapisano data/stage0/eurostat_report.json")


if __name__ == "__main__":
    main()