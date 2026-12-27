"""raw -> staging: ostatnia wersja obserwacji, okno od 2000 r., kody jak w Eurostacie."""
from ingestion.run import KEY, RAW, START_YEAR, build_queries, latest, load_raw


def build_staging(raw_path=RAW, queries=None):
    raw = load_raw(raw_path)
    current = {(q.indicator_id, q.dataset, q.filters_key) for q in (queries or build_queries())}
    df = latest(raw)
    # po zmianie filtrów w katalogu stare serie zostają w raw, ale nie idą dalej
    df = df[[k in current for k in zip(df.indicator_id, df.dataset, df.filters)]]
    df = df[df.period.str[:4].astype(int) >= START_YEAR]
    df = df.rename(columns={"period": "time_id", "geo": "source_geo_code"})
    cols = ["source_geo_code" if c == "geo" else "time_id" if c == "period" else c for c in KEY]
    assert not df.duplicated(cols).any(), "duplikaty w staging"
    return df.sort_values(cols).reset_index(drop=True)
