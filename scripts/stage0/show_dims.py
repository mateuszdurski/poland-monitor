import json
from pathlib import Path

rep = json.loads(Path("data/stage0/eurostat_report.json").read_text(encoding="utf-8"))
WANT = ["namq_10_gdp", "gov_10a_taxag", "gov_10a_main", "une_rt_m", "demo_pjan",
        "gov_10q_ggdebt", "gov_10dd_edpt1", "gov_10q_ggnfa", "lfsi_emp_q", "lfsi_emp_a",
        "nama_10_pc", "prc_hicp_manr", "sts_inpr_m", "demo_gind", "ilc_peps01n"]
seen = set()
for name, r in rep["country"].items():
    ds = r["dataset"]
    if ds not in WANT or ds in seen:
        continue
    seen.add(ds)
    print(f"\n=== {ds} ({name}) pierwszy={r.get('first_period')} ostatni={r.get('last_period_full')}")
    if "full_error" in r:
        print("  full_error:", r["full_error"][:200])
    for d, v in r.get("dimensions", {}).items():
        if d in ("time", "geo", "freq") or v["n"] <= 1 and d != "unit":
            continue
        vals = "; ".join(f"{k}={lab[:28]}" for k, lab in list(v["values"].items())[:14])
        print(f"  {d} ({v['n']}): {vals}")