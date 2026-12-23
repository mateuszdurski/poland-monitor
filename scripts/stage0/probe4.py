"""Etap 0, krok 4: ostatnie testy przed katalogiem.
Uruchom: python scripts/stage0/probe4.py
"""
import json
import time

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
BDL = "https://bdl.stat.gov.pl/api/v1"
NBP = "https://api.nbp.pl/api/exchangerates/rates/a/eur"

REG = {
    "r_ludnosc": ("demo_r_d2jan", dict(sex="T", age="TOTAL", unit="NR")),
    "r_dlugosc_zycia": ("demo_r_mlifexp", dict(sex="T", age="Y_LT1", unit="YR")),
    "r_bezrobocie": ("lfst_r_lfu3rt", dict(isced11="TOTAL", sex="T", age="Y15-74", unit="PC")),
    "r_pkb": ("nama_10r_2gdp", dict(unit="PPS_EU27_2020_HAB")),
    "r_zatrudnienie": ("lfst_r_lfe2emprt", dict(sex="T", age="Y20-64", unit="PC")),
}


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


def series(ds, geo, f):
    code, js = get(ds, geo=geo, **f)
    if code != 200 or not isinstance(js, dict) or "id" not in js:
        return None, f"HTTP {code} {json.dumps(js)[:200] if js else ''}"
    multi = {d: s for d, s in zip(js["id"], js["size"]) if s > 1 and d != "time"}
    if multi:
        return None, f"niejednoznaczne wymiary: {multi}"
    t = keys_of(js["dimension"]["time"]["category"])
    vals = js.get("value", {})
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    return {t[int(k)]: v for k, v in vals.items()}, None


def run(name, ds, f, geos):
    for geo in geos:
        s, err = series(ds, geo, f)
        if s:
            ks = sorted(s)
            print(f"OK  {name:16s} {ds:15s} {geo:10s} {ks[0]}..{ks[-1]} n={len(ks)} ostatnia={s[ks[-1]]}")
        else:
            print(f"ERR {name:16s} {ds:15s} {geo:10s} {err or 'brak wartości'}")
        time.sleep(0.4)


def arope_compare():
    print("\n=== AROPE: nowa (n) vs stara seria, 2014-2021 ===")
    for geo in ("PL", "EU27_2020"):
        for ds in ("ilc_peps01n", "ilc_peps01"):
            s, err = series(ds, geo, dict(unit="PC", age="TOTAL", sex="T"))
            print(f"  {geo:10s} {ds:12s}", {k: v for k, v in sorted(s.items()) if "2014" <= k <= "2021"} if s else err)


def eurostat_part():
    print("=== HICP v2 ===")
    run("hicp_m", "prc_hicp_minr", dict(unit="RCH_A", coicop18="TOTAL"), ["PL", "EU27_2020", "DE"])
    run("hicp_a", "prc_hicp_ainr", dict(unit="RCH_A_AVG", coicop18="TOTAL"), ["PL", "EU27_2020"])
    print("\n=== zatrudnienie 20-64, dłuższy szereg ===")
    f = dict(unit="PC", sex="T", age="Y20-64", citizen="TOTAL")
    run("zatrudn_roczne", "lfsa_ergan", f, ["PL", "EU27_2020"])
    run("zatrudn_kwart", "lfsq_ergan", f, ["PL", "EU27_2020"])
    arope_compare()
    print("\n=== regiony: dzietność i PL9 (całe Mazowieckie, NUTS1) ===")
    run("r_dzietnosc", "demo_r_find2", dict(indic_de="TOTFERRT", unit="NR"), ["PL21", "PL91", "PL92", "PL9"])
    for name, (ds, f) in REG.items():
        run(name, ds, f, ["PL9", "PL91"])
    print("\n=== koszt pracy (kandydat UE do porównania płac) ===")
    run("koszt_pracy_h", "lc_lci_lev", dict(unit="EUR", lcstruct="D11", nace_r2="B-S"), ["PL", "EU27_2020", "DE"])


def bdl(path, **p):
    r = requests.get(f"{BDL}/{path}", params={"format": "json", "lang": "pl", **p}, timeout=60)
    time.sleep(0.4)
    return r.status_code, (r.json() if r.ok else r.text[:200])


def bdl_data(vid, level, years):
    code, js = bdl(f"data/by-variable/{vid}", **{"unit-level": level, "year": years, "page-size": 30})
    if not isinstance(js, dict):
        return f"HTTP {code} {js}"
    res = js.get("results", [])
    first = res[0] if res else {}
    return f"HTTP {code}, jednostek: {len(res)}, próbka: {json.dumps(first, ensure_ascii=False)[:230]}"


def bdl_part():
    print("\n=== BDL: płace ===")
    cands = {}
    queries = [("variables/search", dict(name=q)) for q in
               ["wynagrodzenia", "przeciętne wynagrodzenie brutto", "wynagrodzenie sektor przedsiębiorstw"]]
    queries.append(("variables", {"subject-id": "P2497"}))
    for path, p in queries:
        code, js = bdl(path, **p, **{"page-size": 100})
        print(f"{path} {p}: HTTP {code}")
        if not isinstance(js, dict):
            continue
        for v in js.get("results", []):
            txt = f"{v.get('n1', '')} {v.get('n2', '')}".lower()
            if "wynagrodz" in txt and "relacji" not in txt:
                cands[v["id"]] = v
    for vid, v in list(cands.items())[:25]:
        print(f"  {vid} | {v.get('subjectId')} | {v.get('n1')} | {v.get('n2')} | level {v.get('level')} | {v.get('measureUnitName')}")
    for vid in list(cands)[:4]:
        print(f"\n  dane {vid}: Polska  ->", bdl_data(vid, 0, [2023, 2024]))
        print(f"  dane {vid}: woj.    ->", bdl_data(vid, 2, [2023, 2024]))
    print("\n=== BDL: saldo migracji 1365234 ===")
    print("  Polska ->", bdl_data(1365234, 0, [2023, 2024]))
    print("  woj.   ->", bdl_data(1365234, 2, [2023, 2024]))


def nbp_part():
    print("\n=== NBP: liczba rekordów ===")
    for a, b in [("2026-01-01", "2026-04-03"), ("2026-01-01", "2026-04-10"), ("2025-01-01", "2025-12-31")]:
        r = requests.get(f"{NBP}/{a}/{b}/", params={"format": "json"}, timeout=60)
        n = len(r.json().get("rates", [])) if r.ok else "-"
        print(f"  {a}..{b} HTTP {r.status_code} rekordów: {n}")
        time.sleep(0.3)


if __name__ == "__main__":
    eurostat_part()
    bdl_part()
    nbp_part()