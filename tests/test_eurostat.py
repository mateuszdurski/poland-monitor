from ingestion import eurostat, run
from warehouse.staging_eurostat import build_staging


class Fake:
    """Udaje API: dwa kraje, dwa miesiące."""
    def __init__(self, values=(1.0, 2.0, 3.0)):
        self.values, self.calls = values, []

    def get(self, url, params, timeout):
        self.calls.append(params)
        js = {"id": ["geo", "time"], "size": [2, 2],
              "dimension": {"geo": {"category": {"index": {"PL": 0, "EU27_2020": 1}}},
                            "time": {"category": {"index": {"2025-01": 0, "2025-02": 1}}}},
              "value": {str(i): v for i, v in zip((0, 1, 2), self.values)},
              "status": {"1": "p"}}
        return type("R", (), {"status_code": 200, "json": lambda self: js})()


Q = run.Query("x", "ds", {"unit": "PC"}, "M")


def test_parse():
    rows = eurostat.parse(Fake().get("", {}, 0).json())
    assert [(r["geo"], r["time"], r["value"]) for r in rows] == [
        ("PL", "2025-01", 1.0), ("PL", "2025-02", 2.0), ("EU27_2020", "2025-01", 3.0)]
    assert rows[1]["status"] == "p"


def test_shift_period():
    assert run.shift_period("2025-02", 12) == "2024-02"
    assert run.shift_period("2025-Q1", 1) == "2024-Q4"
    assert run.shift_period("2001", 3) == "2000"


def test_delta_idempotent_and_revision(tmp_path):
    path, api = tmp_path / "raw.parquet", Fake()
    run.ingest([Q], path, session=api, pause=0)
    run.ingest([Q], path, session=api, pause=0)
    assert len(run.load_raw(path)) == 3
    assert [c["sinceTimePeriod"] for c in api.calls] == ["2000-01", "2024-01"]
    summary, _ = run.ingest([Q], path, session=Fake((1.0, 2.5, 3.0)), pause=0)
    assert summary[0][4] == 1
    assert len(build_staging(path, [Q])) == 3


def test_failure_is_isolated(tmp_path):
    class Flaky(Fake):
        def get(self, url, params, timeout):
            if url.endswith("zly"):
                return type("R", (), {"status_code": 400, "text": "bad"})()
            return super().get(url, params, timeout)

    bad = run.Query("y", "zly", {}, "M")
    summary, errors = run.ingest([bad, Q], tmp_path / "r.parquet", session=Flaky(), pause=0)
    assert len(summary) == 1 and len(errors) == 1
