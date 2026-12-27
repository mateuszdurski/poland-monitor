"""Buduje bazę DuckDB od zera:  python -m warehouse.build"""
import argparse
from pathlib import Path

import duckdb
import pandas as pd

from warehouse.catalog import read_config, validate_indicators
from warehouse.dim_time import build_dim_time

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "data" / "poland_monitor.duckdb"
SQL_DIR = ROOT / "warehouse" / "sql"

# tabela -> plik CSV; kolejność wynika z kluczy obcych
DICTIONARIES = {
    "core.dim_source": "sources",
    "core.dim_unit": "units",
    "core.dim_obs_status": "obs_status",
    "core.dim_geo": "dim_geo",
    "core.geo_crosswalk": "geo_crosswalk",
    "core.dim_indicator": "indicators",
}


def _insert(con: duckdb.DuckDBPyConnection, table: str, df: pd.DataFrame) -> None:
    con.register("df_in", df)
    con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM df_in")
    con.unregister("df_in")


def build(db_path: Path = DB_PATH) -> Path:
    """Tworzy bazę w pliku tymczasowym i podmienia starą dopiero po sukcesie."""
    errors = validate_indicators(read_config("indicators"))
    if errors:
        raise ValueError("Błędy w config/indicators.csv:\n" + "\n".join(errors))

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)

    con = duckdb.connect(str(tmp))
    try:
        for sql_file in sorted(SQL_DIR.glob("*.sql")):
            con.execute(sql_file.read_text(encoding="utf-8"))
        _insert(con, "core.dim_time", build_dim_time())
        for table, name in DICTIONARIES.items():
            _insert(con, table, read_config(name))
    finally:
        con.close()

    tmp.replace(db_path)
    return db_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DB_PATH)
    path = build(parser.parse_args().db)
    with duckdb.connect(str(path), read_only=True) as con:
        for table in ["core.dim_time", *DICTIONARIES]:
            count = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
            print(f"{table:<22} {count:>6}")
    print(f"OK: {path}")


if __name__ == "__main__":
    main()
