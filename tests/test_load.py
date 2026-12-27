import duckdb
import pandas as pd

from ingestion import run
from warehouse.load import load, obs_status


def test_obs_status():
    assert [obs_status(f) for f in ("", "bep", "be", "b", "u")] == [
        "final", "provisional", "estimate", "break", "final"]


def test_load_core(tmp_path):
    pyramid = run.Query("piramida_wieku", "demo_pjan", {}, "Y")
    debt = run.Query("dlug_pkb", "ds", {}, "Q")

    def row(q, geo, period, sex="", age=""):
        return [q.indicator_id, q.dataset, q.filters_key, q.grain, geo, sex, age, period,
                1.0, "p", "2026-01-01T10:00:00+00:00"]

    raw = pd.DataFrame([row(debt, "PL", "2025-Q4"), row(pyramid, "EL", "2025", "F", "Y1"),
                        row(pyramid, "EL", "2025", "F", "TOTAL")], columns=run.COLUMNS)
    run.save_raw(raw, tmp_path / "raw.parquet")
    db = load(tmp_path / "t.duckdb", tmp_path / "raw.parquet", [pyramid, debt])
    with duckdb.connect(str(db), read_only=True) as con:
        assert con.execute("SELECT count(*) FROM core.fact_observation").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM core.fact_population_age").fetchone()[0] == 1
