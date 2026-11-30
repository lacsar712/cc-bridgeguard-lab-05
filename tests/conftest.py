"""桥停用禁止新锁定意图 — 复现夹具。

每个用例使用独立 SQLite 文件，避免沿革/审计/争用痕在用例间串味。
既有 test_smoke / test_paths 自带同名 `client` fixture，会覆盖此处，不受影响。
"""
from __future__ import annotations

import pytest


@pytest.fixture()
def fresh_client(tmp_path):
    from fastapi.testclient import TestClient

    import db as dbmod

    dbmod.DB_PATH = tmp_path / "app.db"
    if dbmod.DB_PATH.exists():
        dbmod.DB_PATH.unlink()
    dbmod.init_db()

    from app import app

    with TestClient(app) as c:
        yield c


@pytest.fixture()
def client(fresh_client):
    return fresh_client
