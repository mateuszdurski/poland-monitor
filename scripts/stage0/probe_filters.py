"""Etap 0, krok 2: próbne zapytania z filtrami, wymiary pozostałych datasetów, szukanie w katalogu.
Uruchom: python scripts/stage0/probe_filters.py
"""
import json
import time

import requests

BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"
TOC = "https://ec.europa.eu/eurostat/api/dissemination/catalogue/toc/txt?lang=en"

PROBES = {
    "pkb_wzrost": ("namq_10_gdp", dict(unit="CLV_PCH_SM", s_adj="SCA", na_item="B1GQ")),
    "pkb_per_capita": ("nama_10_pc", dict(unit="CP_PPS_EU27_2020_HAB", na_item="B1GQ")),
    "pkb_nominalny_q": ("namq_10_gdp", dict(unit="CP_MEUR", s_adj="NSA", na_item="B1GQ")),
    "pkb_nominalny_y": ("nama_10_gdp", dict(unit="CP_MEUR", na_item="B1GQ")),
    "inflacja_stare": ("prc_hicp_manr", dict(unit="RCH_A", coicop="CP00")),
    "produkcja_przem": ("sts_inpr_m", dict(nace_r2="B-D", s_adj="SCA", unit="I21")),
    "dlug_pkb": ("gov_10q_ggdebt", dict(na_item="GD", sector="S13", unit="PC_GDP")),
    "deficyt_y": ("gov_10dd_edpt1", dict(na_item="B9", sector="S13", unit="PC_GDP")),
    "deficyt_q": ("gov_10q_ggnfa", dict(na_item="B9", sector="S13", unit="PC_GDP", s_adj="NSA")),
    "dochody_y": ("gov_10a_main", dict(na_item="TR", sector="S13", unit="PC_GDP")),
    "wydatki_y": ("gov_10a_main", dict(na_item="TE", sector="S13", unit="PC_GDP")),
    "podatki_ogolem": ("gov_10a_taxag", dict(na_item="D2_D5_D91_D61_M_D995", sector="S13_S212", unit="PC_GDP")),
    "vat": ("gov_10a_taxag", dict(na_item="D211", sector="S13_S212", unit="PC_GDP")),
    "pit_D51A": ("gov_10a_taxag", dict(na_item="D51A", sector="S13_S212", unit="PC_GDP")),
    "cit_D51B": ("gov_10a_taxag", dict(na_item="D51B", sector="S13_S212", unit="PC_GDP")),
    "bezrobocie": ("une_rt_m", dict(s_adj="SA", age="TOTAL", sex="T", unit="PC_ACT")),
    "bezrobocie_mlodych": ("une_rt_m", dict(s_adj="SA", age="Y_LT25", sex="T", unit="PC_ACT")),
    "zatrudnienie_q": ("lfsi_emp_q", dict(indic_em="EMP_LFS", s_adj="SA", sex="T", age="Y20-64", unit="PC_POP")),
    "zatrudnienie_y": ("lfsi_emp_a", dict(indic_em="EMP_LFS", sex="T", age="Y20-64", unit="PC_POP")),
    "ludnosc": ("demo_pjan", dict(unit="NR", age="TOTAL", sex="T")),
    "migracja": ("demo_gind", dict(indic_de="CNMIGRAT")),
    "dzietnosc": ("demo_find", dict(indic_de="TOTFERRT")),
    "dlugosc_zycia": ("demo_mlexpec", dict(age="Y_LT1", sex="T")),
    "arope": ("ilc_peps01n", dict(unit="PC", age="TOTAL", sex="T")),
    "gini": ("ilc_di12", dict()),
    "wyzsze_wykszt": ("edat_lfse_03", dict(sex="T", age="Y25-64", isced11="ED5-8", unit="PC")),
    "pkb_per_capita_alt": ("tec00114", dict()),
}

# datasety, których wymiarów jeszcze nie znam: (dataset, geo)
DIMS = [("demo_find", "PL"), ("demo_mlexpec", "PL"), ("ilc_di12", "PL"), ("edat_lfse_03", "PL"),
        ("nama_10_gdp", "PL"), ("tec00114", "PL"), ("demo_gind", "PL"),
        ("demo_r_d2jan", "PL92"), ("demo_r_frate2", "PL92"), ("demo_r_mlifexp", "PL92"),
        ("lfst_r_lfu3rt", "PL92"), ("nama_10r_2gdp", "PL92"), ("lfst_r_lfe2emprt", "PL92")]

# (dataset, wymiar, kody lub fragmenty etykiet do wypisania)
LABELS = [
    ("gov_10a_taxag", "na_item", ["D2_D5_D91", "D211", "D5", "D51", "D61", "Total", "income", "VAT"]),
    ("gov_10a_main", "na_item", ["TR", "TE"]),
    ("namq_10_gdp", "unit", ["PCH", "percentage change"]),
]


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
    extra = {"sinceTimePeriod": "2000"} if ds.startswith("namq") else {}
    code, js = get(ds, geo=geo, **f, **extra)
    if code != 200 or not isinstance(js, dict) or "id" not in js:
        return {"ok": False, "http": code, "err": json.dumps(js)[:250] if js else ""}
    ids, size = js["id"], js["size"]
    multi = {d: s for d, s in zip(ids, size) if s > 1 and d != "time"}
    t = keys_of(js["dimension"]["time"]["category"])
    vals = js.get("value", {})
    if isinstance(vals, list):
        vals = {str(i): v for i, v in enumerate(vals) if v is not None}
    if multi:
        return {"ok": False, "http": code, "err": f"niejednoznaczne wymiary: {multi}"}
    if not vals:
        return {"ok": False, "http": code, "err": "brak wartości"}
    ks = sorted(int(k) for k in vals)
    return {"ok": True, "first": t[ks[0]], "last": t[ks[-1]], "n": len(ks), "last_value": vals[str(ks[-1])]}


def show_dims(ds, geo):
    code, js = get(ds, geo=geo, lastTimePeriod=1)
    print(f"\n--- {ds} (geo={geo}) HTTP {code}")
    if not isinstance(js, dict) or "id" not in js:
        print("   błąd:", json.dumps(js)[:250] if js else "")
        return
    for d in js["id"]:
        if d in ("time", "geo", "freq"):
            continue
        cat = js["dimension"][d]["category"]
        ks = keys_of(cat)
        lab = cat.get("label", {})
        print(f"   {d} ({len(ks)}): " + "; ".join(f"{k}={lab.get(k, '')[:30]}" for k in ks[:40]))


def show_labels(ds, dim, needles):
    code, js = get(ds, geo="PL", lastTimePeriod=1)
    print(f"\n--- etykiety {ds}.{dim}")
    if not isinstance(js, dict) or "id" not in js:
        print("   błąd", code)
        return
    cat = js["dimension"][dim]["category"]
    lab = cat.get("label", {})
    for k in keys_of(cat):
        if k in needles or any(n.lower() in lab.get(k, "").lower() for n in needles if len(n) > 3):
            print(f"   {k} = {lab.get(k, '')[:110]}")


def toc_search(words):
    print("\n--- katalog Eurostatu")
    try:
        txt = requests.get(TOC, timeout=180).text
    except Exception as e:
        print("   błąd pobierania katalogu:", e)
        return
    for w in words:
        print(f"  [{w}]")
        n = 0
        for line in txt.splitlines():
            if w.lower() in line.lower():
                parts = [p.strip().strip('"') for p in line.split("\t")]
                print("   ", " | ".join(parts[:3]))
                n += 1
                if n >= 40:
                    break


def main():
    print("=== PRÓBY Z FILTRAMI ===")
    for name, (ds, f) in PROBES.items():
        for geo in ("PL", "EU27_2020"):
            r = probe(ds, geo, f)
            if r["ok"]:
                print(f"OK  {name:20s} {ds:16s} {geo:10s} {r['first']}..{r['last']} n={r['n']} ostatnia={r['last_value']}")
            else:
                print(f"ERR {name:20s} {ds:16s} {geo:10s} HTTP {r['http']} {r['err']}")
            time.sleep(0.4)
    print("\n=== WYMIARY POZOSTAŁYCH DATASETÓW ===")
    for ds, geo in DIMS:
        show_dims(ds, geo)
        time.sleep(0.4)
    print("\n=== ETYKIETY ===")
    for ds, dim, needles in LABELS:
        show_labels(ds, dim, needles)
    toc_search(["HICP", "at risk of poverty or social exclusion"])


if __name__ == "__main__":
    main()