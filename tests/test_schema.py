import duckdb
import pytest

from warehouse.build import build
from warehouse.catalog import read_config, validate_indicators


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_schemas_and_tables(con):
    schemas = {r[0] for r in con.execute("SELECT schema_name FROM duckdb_schemas()").fetchall()}
    assert {"raw", "staging", "core", "mart", "meta"} <= schemas
    tables = {r[0] for r in con.execute(
        "SELECT schema_name || '.' || table_name FROM duckdb_tables()").fetchall()}
    assert {"core.dim_time", "core.dim_geo", "core.geo_crosswalk", "core.dim_indicator",
            "core.fact_observation", "core.fact_population_age", "meta.etl_log"} <= tables


def test_time_hierarchy(con):
    years = one(con, "SELECT count(*) FROM core.dim_time WHERE grain = 'Y'")
    assert one(con, "SELECT min(year) FROM core.dim_time") == 2000
    assert one(con, "SELECT count(*) FROM core.dim_time WHERE grain = 'Q'") == 4 * years
    assert one(con, "SELECT count(*) FROM core.dim_time WHERE grain = 'M'") == 12 * years
    # każdy miesiąc leży w swoim kwartale, a kwartał w swoim roku
    for child, key, parent in [("M", "quarter_id", "Q"), ("M", "year_id", "Y"), ("Q", "year_id", "Y")]:
        assert one(con, f"""
            SELECT count(*) FROM core.dim_time c
            LEFT JOIN core.dim_time p ON p.time_id = c.{key} AND p.grain = '{parent}'
             AND c.date_start >= p.date_start AND c.date_end <= p.date_end
            WHERE c.grain = '{child}' AND p.time_id IS NULL""") == 0


def test_geo_counts(con):
    counts = dict(con.execute("SELECT geo_level, count(*) FROM core.dim_geo GROUP BY 1").fetchall())
    assert counts == {"ue": 1, "kraj": 27, "wojewodztwo": 16, "podregion": 2}
    assert one(con, """SELECT count(*) FROM core.dim_geo c
        LEFT JOIN core.dim_geo p ON p.geo_id = c.parent_geo_id
        WHERE c.parent_geo_id IS NOT NULL AND p.geo_id IS NULL""") == 0


def test_crosswalk_voivodeships(con):
    rows = con.execute("""
        SELECT g.teryt, b.source_code, e.source_code, g.nuts_code
        FROM core.dim_geo g
        JOIN core.geo_crosswalk b ON b.geo_id = g.geo_id AND b.source = 'bdl'
        JOIN core.geo_crosswalk e ON e.geo_id = g.geo_id AND e.source = 'eurostat'
        WHERE g.geo_level = 'wojewodztwo'""").fetchall()
    assert len(rows) == 16
    for teryt, bdl, eurostat, nuts in rows:
        assert len(bdl) == 12 and bdl[2:4] == teryt
        assert eurostat == nuts
    assert {r[2] for r in rows if r[0] == "14"} == {"PL9"}


def test_mazovian_subregions(con):
    rows = con.execute("""SELECT geo_id, parent_geo_id FROM core.dim_geo
        WHERE geo_level = 'podregion' ORDER BY 1""").fetchall()
    assert rows == [("PL91", "WOJ_14"), ("PL92", "WOJ_14")]


def test_indicator_catalog(con):
    assert one(con, "SELECT count(*) FROM core.dim_indicator") == 24
    assert one(con, """SELECT count(*) FROM core.dim_indicator
        WHERE list_contains(string_split(geo_levels, ';'), 'woj')""") == 8
    assert validate_indicators(read_config("indicators")) == []


def test_validation_catches_errors():
    df = read_config("indicators")
    df.loc[0, "filters"] = "{zepsute"
    df.loc[1, "time_levels"] = "M;Q;Y"
    assert len(validate_indicators(df)) == 2


def test_fact_rejects_unknown_keys_and_duplicates(tmp_path):
    path = build(tmp_path / "facts.duckdb")
    insert = """INSERT INTO core.fact_observation VALUES
        ('dlug_pkb', ?, '2025-Q4', 1.0, 'final', TIMESTAMP '2026-01-01')"""
    with duckdb.connect(str(path)) as con:
        con.execute(insert, ["PL"])
        with pytest.raises(duckdb.ConstraintException):
            con.execute(insert, ["PL"])
        with pytest.raises(duckdb.ConstraintException):
            con.execute(insert, ["XX"])


def test_rebuild_is_idempotent(tmp_path):
    def snapshot():
        path = build(tmp_path / "twice.duckdb")
        with duckdb.connect(str(path), read_only=True) as con:
            return [con.execute(f"SELECT * FROM core.{t} ORDER BY ALL").fetchall()
                    for t in ("dim_time", "dim_geo", "geo_crosswalk", "dim_indicator")]
    assert snapshot() == snapshot()
