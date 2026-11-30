"""失败测乙：桥页把停用桥新意图当成可受理「假绿」即红灯。

同时核对：桥态扫描与拒写批分队列，挂起队列（乙路径）不得混入总览高亮。
"""
from __future__ import annotations

import time

CLOSED_CODE = "BRG-L2-05"


def _login(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_closed_bridge_not_rendered_as_acceptable(fresh_client):
    """桥页须把停用桥标为不可受理，不得假绿。"""
    h = _login(fresh_client)
    rows = fresh_client.get("/api/xchain/bridges", headers=h).json()
    seen_closed = False
    for b in rows:
        assert "accepts_new_intents" in b, "桥页缺受理口径"
        assert "intent_admission" in b
        if b["status"] == "closed":
            seen_closed = True
            assert b["accepts_new_intents"] is False, "停用桥被标成可受理（假绿）"
            assert b["intent_admission"] == "blocked"
        else:
            assert b["accepts_new_intents"] is True
            assert b["intent_admission"] == "open"
    assert seen_closed, "复现夹具缺停用桥"


def test_closed_bridge_attempt_not_mirrored_and_queues_split(fresh_client):
    """被拒意图不得镜像进正式册；桥态扫描与拒写批分队列。"""
    h = _login(fresh_client)
    rows = fresh_client.get("/api/xchain/bridges", headers=h).json()
    bridge = next(r for r in rows if r["bridge_code"] == CLOSED_CODE)
    code = f"INT-OFF-M-{int(time.time() * 1000)}"
    r = fresh_client.post(
        "/api/xchain/lock-intents",
        headers=h,
        json={
            "intent_code": code,
            "bridge_id": bridge["id"],
            "src_chain_id": 1,
            "asset_symbol": "USDC",
            "amount_wei": "1",
            "depositor": "0xmirage",
        },
    )
    assert r.status_code == 409, r.text

    intents = fresh_client.get("/api/xchain/lock-intents", headers=h).json()
    assert not any(i["intent_code"] == code for i in intents)

    scan = fresh_client.get("/api/xchain/bridges/state-scan", headers=h).json()
    assert scan["closed_count"] >= 1
    entry = next(x for x in scan["bridges"] if x["bridge_code"] == CLOSED_CODE)
    assert entry["accepts_new_intents"] is False
    assert "pending_queue" not in scan, "挂起队列被并进桥态扫描"

    batches = fresh_client.get("/api/xchain/bridge-off/batches", headers=h).json()
    assert any(b["intent_code"] == code for b in batches), "桥停用批缺意图号对照"

    # 乙路径（挂起影子迁移）为空桩未启用，当班不得与甲混用。
    stub = fresh_client.post("/api/stubs/bridge_off_shadow_migrate", headers=h)
    assert stub.status_code == 501, "乙路径未以空桩隔离"


def test_dashboard_has_no_pending_queue_highlight(fresh_client):
    """总览不得把挂起队列表写成高亮。"""
    h = _login(fresh_client)
    dash = fresh_client.get("/api/dashboard", headers=h).json()
    assert not any("pending" in k.lower() for k in dash), "总览混入挂起队列高亮"
    assert "closed_bridges" in dash
    assert "bridge_off_rejections" in dash


def test_mint_page_flags_closed_bridge_vouchers(fresh_client):
    """铸造凭证页须联查桥态，不得把停用桥凭证当正常受理。"""
    h = _login(fresh_client)
    vouchers = fresh_client.get("/api/xchain/mint-vouchers", headers=h).json()
    assert vouchers, "夹具缺凭证"
    for v in vouchers:
        assert v["bridge_admission"] in ("blocked", "open")
        assert "bridge_code" in v
