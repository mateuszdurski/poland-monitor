"""Etap 0, kroki 2b i 3: Eurostat (poprawki), BDL, NBP.
Uruchom: python scripts/stage0/probe2.py
"""
import json
import time

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
BDL = "https://bdl.stat.gov.pl/api/v1"
NBP = "https://api.nbp.pl/api/exchangerates/rates/a/eur"

PROBES = {
    "produkcja_yoy": ("sts_inpr_m", dict(nace_r2="B-D", s_adj="CA", unit="PCH_SM")),
    "pit_D51A_C1": ("gov_10a_taxag", dict(na_item="D51A_C1", sector="S13_S212", unit="PC_GDP")),
    "cit_D51B_C2": ("gov_10a_taxag", dict(na_item="D51B_C2", sector="S13_S212", unit="PC_GDP")),
    "gini": ("ilc_di12", dict(age="TOTAL", statinfo="GINI_HND")),
    "arope_stare": ("ilc_peps01", dict(unit="PC", age="TOTAL", sex="T")),
    "zatrudnienie_alt": ("lfsa_ergan", dict(unit="PC", sex="T", age="Y20-64")),
    "dzietnosc": ("demo_find", dict(indic_de="TOTFERRT")),
}
REGIONAL = {
    "r_ludnosc": ("demo_r_d2jan", dict(sex="T", age="TOTAL", unit="NR")),
    "r_dzietnosc": ("demo_r_find2", dict(indic_de="TOTFERRT")),
    "r_dlugosc_zycia": ("demo_r_mlifexp", dict(sex="T", age="Y_LT1", unit="YR")),
    "r_bezrobocie": ("lfst_r_lfu3rt", dict(isced11="TOTAL", sex="T", age="Y15-74", unit="PC")),
    "r_pkb": ("nama_10r_2gdp", dict(unit="PPS_EU27_2020_HAB")),
    "r_zatrudnienie": ("lfst_r_lfe2emprt", dict(sex="T", age="Y20-64", unit="PC")),
}
DIMS = ["prc_hicp_minr", "prc_hicp_ainr", "demo_r_find2", "lfsa_ergan", "ilc_peps01", "lc_lci_lev"]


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


def probe(ds, geo, f):
    code, js = get(ds, geo=geo, **f)
    if code != 200 or not isinstance(js, dict) or "id" not in js:
        return {"ok": False, "http": code, "err": json.dumps(js)[:250] if js else ""}
    multi = {d: s for d, s in zip(js["id"], js["size"]) if s > 1 and d != "time"}
    if multi:
        return {"ok": False, "http": code, "err": f"niejednoznaczne wymiary: {multi}"}
    t = keys_of(js["dimension"]["time"]["category"])
    vals = js.get("value", {})
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    if not vals:
        return {"ok": False, "http": code, "err": "brak wartości"}
    ks = sorted(int(k) for k in vals)
    return {"ok": True, "first": t[ks[0]], "last": t[ks[-1]], "n": len(ks), "v": vals[str(ks[-1])]}


def run(name, ds, f, geos):
    for geo in geos:
        r = probe(ds, geo, f)
        if r["ok"]:
            print(f"OK  {name:18s} {ds:16s} {geo:10s} {r['first']}..{r['last']} n={r['n']} ostatnia={r['v']}")
        else:
            print(f"ERR {name:18s} {ds:16s} {geo:10s} HTTP {r['http']} {r['err']}")
        time.sleep(0.4)


def show_dims(ds, geo="PL"):
    code, js = get(ds, geo=geo, lastTimePeriod=1)
    print(f"\n--- {ds} (geo={geo}) HTTP {code}")
    if not isinstance(js, dict) or "id" not in js:
        print("   błąd:", json.dumps(js)[:250] if js else "")
        return None
    for d in js["id"]:
        if d in ("time", "geo", "freq"):
            continue
        cat = js["dimension"][d]["category"]
        ks, lab = keys_of(cat), cat.get("label", {})
        print(f"   {d} ({len(ks)}): " + "; ".join(f"{k}={lab.get(k, '')[:30]}" for k in ks[:25]))
    return js


def hicp(ds):
    js = show_dims(ds)
    if not js:
        return
    f = {}
    for d in js["id"]:
        if d in ("time", "geo", "freq"):
            continue
        ks = keys_of(js["dimension"][d]["category"])
        for w in ("CP00", "RCH_A"):
            if w in ks:
                f[d] = w
    print("   filtry auto:", f)
    run("hicp", ds, f, ["PL", "EU27_2020"])


def nuts2():
    code, js = get("demo_r_d2jan", sex="T", age="TOTAL", lastTimePeriod=1)
    print("\n--- regiony PL w demo_r_d2jan")
    cat = js["dimension"]["geo"]["category"]
    lab = cat.get("label", {})
    for k in keys_of(cat):
        if k.startswith("PL"):
            print(f"   {k:6s} NUTS{len(k) - 2}  {lab.get(k, '')}")


def bdl(path, **p):
    r = requests.get(f"{BDL}/{path}", params={"format": "json", "lang": "pl", **p}, timeout=60)
    time.sleep(0.4)
    rate = {k: v for k, v in r.headers.items() if "limit" in k.lower() or "remain" in k.lower()}
    return r.status_code, rate, (r.json() if r.ok else r.text[:200])


def bdl_part():
    print("\n=== BDL ===")
    code, rate, js = bdl("units", level=2, **{"page-size": 50})
    print("units level 2: HTTP", code, "nagłówki limitów:", rate)
    if isinstance(js, dict):
        res = js.get("results", [])
        print("  liczba jednostek:", len(res), "(oczekiwane 16)")
        for u in res:
            print("  ", u.get("id"), u.get("name"))
    for q in ["przeciętne miesięczne wynagrodzenia brutto", "saldo migracji"]:
        code, rate, js = bdl("variables/search", name=q, **{"page-size": 25})
        print(f"\nszukanie '{q}': HTTP {code}")
        if isinstance(js, dict):
            res = js.get("results", [])
            if res:
                print("  pola:", list(res[0].keys()))
            for v in res:
                print("  ", v.get("id"), "| subject", v.get("subjectId"), "|", v.get("n1"), "|", v.get("n2"),
                      "| level", v.get("level"), "|", v.get("measureUnitName"))
            if q.startswith("przeciętne") and res:
                vid = res[0]["id"]
                code, rate, d = bdl(f"data/by-variable/{vid}", **{"unit-level": 2, "year": [2023, 2024], "page-size": 20})
                print(f"  próba danych dla zmiennej {vid}: HTTP {code} limity: {rate}")
                if isinstance(d, dict):
                    print("  ", json.dumps(d.get("results", [])[:2], ensure_ascii=False)[:600])


def nbp_part():
    print("\n=== NBP ===")
    for label, path in [("last/3", "last/3/"), ("93 dni", "2026-01-01/2026-04-03/"), ("100 dni", "2026-01-01/2026-04-10/")]:
        r = requests.get(f"{NBP}/{path}", params={"format": "json"}, timeout=60)
        print(f"  {label:8s} HTTP {r.status_code}", r.text[:120].replace("\n", " "))
        time.sleep(0.3)


def main():
    print("=== EUROSTAT: poprawki ===")
    for name, (ds, f) in PROBES.items():
        run(name, ds, f, ["PL", "EU27_2020", "DE"])
    print("\n=== EUROSTAT: regiony ===")
    nuts2()
    for name, (ds, f) in REGIONAL.items():
        run(name, ds, f, ["PL92", "PL21"])
    print("\n=== EUROSTAT: wymiary i HICP v2 ===")
    for ds in DIMS:
        if ds.startswith("prc_hicp"):
            hicp(ds)
        else:
            show_dims(ds)
    bdl_part()
    nbp_part()


if __name__ == "__main__":
    main()