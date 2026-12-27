import duckdb
import pytest

from warehouse.build import build


@pytest.fixture(scope="session")
def db_path(tmp_path_factory):
    return build(tmp_path_factory.mktemp("db") / "test.duckdb")


@pytest.fixture
def con(db_path):
    with duckdb.connect(str(db_path), read_only=True) as connection:
        yield connection
