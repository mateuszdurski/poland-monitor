"""Ingestion Eurostat z deltą.  python -m ingestion.run [--full] [--only ID ...]"""
import argparse
import json
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

from ingestion import eurostat

CATALOG = Path("config/indicators.csv")
RAW = Path("data/raw/eurostat.parquet")
START_YEAR = 2000
REVISE = {"M": 12, "Q": 8, "Y": 3}  # ile ostatnich okresów nadpisujemy
KEY = ["indicator_id", "dataset", "filters", "grain", "geo", "sex", "age", "period"]
COLUMNS = KEY + ["value", "status", "fetched_at"]


@dataclass
class Query:
    indicator_id: str
    dataset: str
    filters: dict
    grain: str  # M / Q / Y
    geo_chunk: int = len(eurostat.GEOS)

    @property
    def filters_key(self):
        return json.dumps(self.filters, sort_keys=True)


def build_queries(catalog=CATALOG):
    df = pd.read_csv(catalog, encoding="utf-8-sig", dtype=str).fillna("")
    queries = []
    for r in df[(df.source == "Eurostat") & (df.api_status == "auto")].itertuples():
        queries.append(Query(r.indicator_id, r.dataset, json.loads(r.filters), r.native_freq))
        if r.dataset_y:
            queries.append(Query(r.indicator_id, r.dataset_y, json.loads(r.filters_y), "Y"))
    # piramida wieku: wszystkie grupy wieku; jeden kraj na zapytanie, żeby uniknąć HTTP 413
    queries.append(Query("piramida_wieku", "demo_pjan",
                         {"unit": "NR", "sex": ["M", "F"]}, "Y", geo_chunk=1))
    return queries


def shift_period(period, back):
    """Cofa okres o `back` kroków, nie dalej niż do START_YEAR."""
    year = int(period[:4])
    if "Q" in period:
        per, n = 4, int(period[-1])
    elif "-" in period:
        per, n = 12, int(period[5:7])
    else:
        per, n = 1, 1
    total = max(year * per + n - 1 - back, START_YEAR * per)
    y, i = divmod(total, per)
    return {1: f"{y}", 4: f"{y}-Q{i + 1}", 12: f"{y}-{i + 1:02d}"}[per]


def first_period(grain):
    return {"M": f"{START_YEAR}-01", "Q": f"{START_YEAR}-Q1", "Y": f"{START_YEAR}"}[grain]


def of_query(raw, q):
    return raw[(raw.indicator_id == q.indicator_id) & (raw.dataset == q.dataset)
               & (raw.filters == q.filters_key)]


def since_for(raw, q, full=False):
    have = of_query(raw, q)
    if full or have.empty:
        return first_period(q.grain)
    # najsłabiej zaktualizowany kraj wyznacza początek, żeby nie zgubić spóźnionych danych
    return shift_period(have.groupby("geo").period.max().min(), REVISE[q.grain])


def run_query(q, since, session, pause=0.5):
    rows = []
    for i in range(0, len(eurostat.GEOS), q.geo_chunk):
        params = {**q.filters, "geo": eurostat.GEOS[i:i + q.geo_chunk], "sinceTimePeriod": since}
        rows += eurostat.parse(eurostat.fetch(q.dataset, params, session))
        time.sleep(pause)
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    out = [{
        "indicator_id": q.indicator_id, "dataset": q.dataset, "filters": q.filters_key,
        "grain": q.grain, "geo": r["geo"], "sex": r.get("sex", ""), "age": r.get("age", ""),
        "period": r["time"], "value": r["value"], "status": r["status"], "fetched_at": now,
    } for r in rows]
    return pd.DataFrame(out, columns=COLUMNS)


def latest(raw):
    """Ostatnia wersja każdej obserwacji."""
    return raw.sort_values("fetched_at", kind="stable").drop_duplicates(KEY, keep="last")


def changes(raw, new):
    """Tylko wiersze nowe albo zrewidowane (idempotencja)."""
    if raw.empty:
        return new
    old = latest(raw)[KEY + ["value", "status"]]
    m = new.merge(old, on=KEY, how="left", suffixes=("", "_old"))
    return m[(m.value != m.value_old) | (m.status != m.status_old)][COLUMNS]


def load_raw(path=RAW):
    return pd.read_parquet(path) if path.exists() else pd.DataFrame(columns=COLUMNS)


def save_raw(raw, path=RAW):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    raw.sort_values(KEY + ["fetched_at"]).to_parquet(tmp, index=False)
    tmp.replace(path)


def ingest(queries, raw_path=RAW, full=False, session=None, pause=0.5):
    """Błąd jednego zapytania nie blokuje pozostałych. Zwraca (podsumowanie, błędy)."""
    session = session or requests.Session()
    raw, summary, errors = load_raw(raw_path), [], []
    for q in queries:
        since = since_for(raw, q, full)
        try:
            new = run_query(q, since, session, pause)
            if new.empty:
                raise RuntimeError(f"pusta odpowiedź od {since}")
        except Exception as e:
            errors.append((q.indicator_id, q.dataset, str(e)))
            print(f"BŁĄD {q.indicator_id} [{q.dataset}]: {e}")
            continue
        added = changes(raw, new)
        if not added.empty:
            raw = added.copy() if raw.empty else pd.concat([raw, added], ignore_index=True)
            save_raw(raw, raw_path)
        missing = sorted(set(eurostat.GEOS) - set(of_query(raw, q).geo))
        summary.append((q.indicator_id, q.dataset, since, len(new), len(added), missing))
        print(f"OK {q.indicator_id:26} {q.dataset:16} od {since:8} "
              f"pobrane={len(new):6} zapisane={len(added):6}"
              + (f" brak geo: {','.join(missing)}" if missing else ""))
    return summary, errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true", help="pobierz całość od 2000 r.")
    ap.add_argument("--only", nargs="*", help="indicator_id do pobrania")
    args = ap.parse_args()
    queries = [q for q in build_queries() if not args.only or q.indicator_id in args.only]
    summary, errors = ingest(queries, full=args.full)
    print(f"\nZapytania OK: {len(summary)}, błędy: {len(errors)}")
    raise SystemExit(1 if errors else 0)


if __name__ == "__main__":
    main()
