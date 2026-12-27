"""Buduje bazę od zera i ładuje Eurostat: raw -> staging -> core.

    python -m warehouse.load
"""
import uuid
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from ingestion.run import RAW
from warehouse.build import DB_PATH, build
from warehouse.staging_eurostat import build_staging

PYRAMID = "piramida_wieku"
# flagi Eurostatu bywają łączone (np. "bep"); wygrywa pierwsza z listy, reszta zostaje w staging
FLAGS = [("p", "provisional"), ("f", "forecast"), ("e", "estimate"), ("b", "break")]


def obs_status(flag: str) -> str:
    return next((name for letter, name in FLAGS if letter in flag), "final")


def load(db_path: Path = DB_PATH, raw_path: Path = RAW, queries=None) -> Path:
    df = build_staging(raw_path, queries)
    if df.empty:
        raise ValueError(f"Brak danych w {raw_path}; najpierw python -m ingestion.run")
    df["obs_status"] = df.status.map(obs_status)
    started = datetime.now(timezone.utc).replace(tzinfo=None)

    build(db_path)
    with duckdb.connect(str(db_path)) as con:
        con.register("df_in", df)
        con.execute("BEGIN")
        con.execute("CREATE TABLE staging.eurostat AS SELECT * FROM df_in")
        unknown = con.execute("""
            SELECT DISTINCT s.source_geo_code FROM staging.eurostat s
            ANTI JOIN core.geo_crosswalk x
              ON x.source = 'eurostat' AND x.source_code = s.source_geo_code""").fetchall()
        if unknown:
            raise ValueError(f"Kody geo spoza geo_crosswalk: {unknown}")
        con.execute("""
            CREATE VIEW staging.eurostat_geo AS
            SELECT s.*, x.geo_id, CAST(left(s.fetched_at, 19) AS TIMESTAMP) AS loaded_at
            FROM staging.eurostat s
            JOIN core.geo_crosswalk x
              ON x.source = 'eurostat' AND x.source_code = s.source_geo_code""")
        con.execute(f"""
            INSERT INTO core.fact_observation BY NAME
            SELECT indicator_id, geo_id, time_id, value, obs_status, loaded_at
            FROM staging.eurostat_geo WHERE indicator_id <> '{PYRAMID}'""")
        # bez TOTAL i UNK, żeby grupy wieku można było bezpiecznie sumować
        con.execute(f"""
            INSERT INTO core.fact_population_age BY NAME
            SELECT geo_id, time_id, sex, age, value, obs_status, loaded_at
            FROM staging.eurostat_geo
            WHERE indicator_id = '{PYRAMID}' AND age NOT IN ('TOTAL', 'UNK')""")
        con.execute("""
            INSERT INTO meta.etl_log
              (run_id, indicator_id, step, status, rows_loaded, latest_period,
               started_at, finished_at)
            SELECT ?, indicator_id, 'core_eurostat', 'ok', count(*), max(time_id), ?, ?
            FROM staging.eurostat GROUP BY indicator_id""",
            [uuid.uuid4().hex, started, datetime.now(timezone.utc).replace(tzinfo=None)])
        con.execute("COMMIT")
    return db_path


def main() -> None:
    path = load()
    with duckdb.connect(str(path), read_only=True) as con:
        for table in ["staging.eurostat", "core.fact_observation", "core.fact_population_age"]:
            print(f"{table:<26} {con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]:>7}")
        print("\nZakres danych (PL | UE27):")
        for row in con.execute("""
            SELECT indicator_id, t.grain,
                   min(f.time_id) FILTER (geo_id = 'PL'), max(f.time_id) FILTER (geo_id = 'PL'),
                   min(f.time_id) FILTER (geo_id = 'EU27_2020'),
                   max(f.time_id) FILTER (geo_id = 'EU27_2020')
            FROM core.fact_observation f JOIN core.dim_time t USING (time_id)
            GROUP BY 1, 2 ORDER BY 1, 2""").fetchall():
            print("{:<26} {} {:>7}..{:<7} | {}..{}".format(*(str(v) for v in row)))
    print(f"OK: {path}")


if __name__ == "__main__":
    main()
