import os

import pytest


@pytest.fixture(autouse=True)
def isolated_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("STORE_INTEL_DB", str(db_path))

    import app.database as db_module

    db_module._engine = None
    db_module.SessionLocal = None
    db_module.init_db()
    yield
    engine = db_module.get_engine()
    db_module.Base.metadata.drop_all(bind=engine)
