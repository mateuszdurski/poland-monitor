"""Etap 0, krok 5: źródło średniej płacy (BDL, alternatywa Eurostat).
Uruchom: python scripts/stage0/probe5.py
"""
import json
import time

import requests

BDL = "https://bdl.stat.gov.pl/api/v1"
BASE = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data"


def bdl(path, **p):
    r = requests.get(f"{BDL}/{path}", params={"format": "json", "lang": "pl", **p}, timeout=60)
    time.sleep(0.4)
    return r.status_code, (r.json() if r.ok else r.text[:200])


def bdl_years(vid, level):
    code, js = bdl(f"data/by-variable/{vid}", **{"unit-level": level, "page-size": 30})
    if not isinstance(js, dict):
        return f"HTTP {code} {js}"
    res = js.get("results", [])
    if not res:
        return f"HTTP {code}, brak danych"
    ys = sorted(v["year"] for v in res[0].get("values", []))
    last = res[0]["values"][-1] if res[0].get("values") else None
    return f"jednostek: {len(res)}, lata {ys[0]}..{ys[-1]} (n={len(ys)}), ostatnia: {last}"


def bdl_part():
    print("=== BDL: tematy ===")
    subjects = {}
    for q in ["wynagrodzenia", "przeciętne miesięczne wynagrodzenia", "wynagrodzenia i świadczenia"]:
        code, js = bdl("subjects/search", name=q, **{"page-size": 100})
        if isinstance(js, dict):
            for s in js.get("results", []):
                subjects[s["id"]] = s
    for sid, s in subjects.items():
        print(f"  {sid} | {s.get('name')} | zmienne: {s.get('hasVariables')}")
    print("\n=== BDL: zmienne w tematach z 'wynagrodz' lub 'przeciętn' ===")
    cands = {}
    for sid, s in subjects.items():
        name = (s.get("name") or "").lower()
        if s.get("hasVariables") and ("wynagrodz" in name or "przeciętn" in name):
            code, js = bdl("variables", **{"subject-id": sid, "page-size": 100})
            if isinstance(js, dict):
                for v in js.get("results", []):
                    txt = f"{v.get('n1', '')} {v.get('n2', '')}".lower()
                    if "brutto" in txt or "przeciętn" in txt:
                        cands[v["id"]] = v
    for vid in range(64425, 64433):
        code, js = bdl(f"variables/{vid}")
        if isinstance(js, dict) and "id" in js:
            cands[js["id"]] = js
    for vid, v in cands.items():
        print(f"  {vid} | {v.get('subjectId')} | {v.get('n1')} | {v.get('n2')} | level {v.get('level')} | {v.get('measureUnitName')}")
    print("\n=== BDL: lata i poziomy dla kandydatów (jednostka zł) ===")
    for vid, v in list(cands.items())[:12]:
        if "zł" in (v.get("measureUnitName") or "") and "relacji" not in (v.get("n1") or "").lower():
            print(f"  {vid} {v.get('n1')} | Polska:", bdl_years(vid, 0))
            print(f"  {vid} {v.get('n1')} | woj.:  ", bdl_years(vid, 2))


def eurostat_part():
    print("\n=== Eurostat: alternatywa dla UE ===")
    tests = [
        ("nama_10_a10", dict(unit="CP_MEUR", na_item="D1", nace_r2="TOTAL")),
        ("nama_10_a10_e", dict(unit="THS_PER", na_item="SAL_DC", nace_r2="TOTAL")),
        ("lc_lci_lev", dict(unit="EUR", lcstruct="D1_D4_MD5", nace_r2="B-S")),
        ("lc_lci_lev", dict(unit="EUR", lcstruct="D11", nace_r2="B-S_X_O")),
    ]
    for ds, f in tests:
        for geo in ("PL", "EU27_2020"):
            r = requests.get(f"{BASE}/{ds}", params={"format": "JSON", "lang": "EN", "geo": geo, **f}, timeout=180)
            try:
                js = r.json()
            except ValueError:
                js = None
            if r.status_code != 200 or not isinstance(js, dict) or "id" not in js:
                print(f"  ERR {ds} {f} {geo}: HTTP {r.status_code} {json.dumps(js)[:160] if js else ''}")
                continue
            multi = {d: s for d, s in zip(js["id"], js["size"]) if s > 1 and d != "time"}
            vals = js.get("value", {})
            n = len(vals)
            t = js["dimension"]["time"]["category"]["index"]
            t = list(t) if isinstance(t, list) else sorted(t, key=t.get)
            print(f"  {ds} {f} {geo}: wartości={n}, okresy {t[0] if t else '-'}..{t[-1] if t else '-'}, wielowartościowe wymiary: {multi}")
            time.sleep(0.4)


if __name__ == "__main__":
    bdl_part()
    eurostat_part()