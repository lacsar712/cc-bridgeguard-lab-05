"""争用失败测：双会话对打抢「桥停意图互斥」，无锁双成即红灯。

赎账双会话压测入口：race_feat_bridge_off_intent。
"""
from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor

CLOSED_CODE = "BRG-L2-05"
MUTEX_KEY = "桥停意图互斥"


def _login(client, user, password):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def race_feat_bridge_off_intent(client, headers_a, headers_b, bridge_id, code_a, code_b):
    """对打入口：两会话同时向停用桥登记锁定意图。"""
    barrier = threading.Barrier(2)

    def fire(headers, code):
        payload = {
            "intent_code": code,
            "bridge_id": bridge_id,
            "src_chain_id": 1,
            "asset_symbol": "WETH",
            "amount_wei": "1",
            "depositor": "0xrace",
        }
        barrier.wait()
        return client.post("/api/xchain/lock-intents", headers=headers, json=payload)

    with ThreadPoolExecutor(max_workers=2) as ex:
        fa = ex.submit(fire, headers_a, code_a)
        fb = ex.submit(fire, headers_b, code_b)
        return fa.result(), fb.result()


def test_race_feat_bridge_off_intent(fresh_client):
    """单一写口：双会话仅一笔记桥停用批，败方只记痕，正式册零增。"""
    ha = _login(fresh_client, "operator", "mint123")
    hb = _login(fresh_client, "admin", "bridge123")
    rows = fresh_client.get("/api/xchain/bridges", headers=ha).json()
    bridge = next(r for r in rows if r["bridge_code"] == CLOSED_CODE)

    before = [
        r
        for r in fresh_client.get("/api/xchain/lock-intents", headers=ha).json()
        if r["bridge_id"] == bridge["id"]
    ]
    stamp = int(time.time() * 1000)
    code_a = f"INT-RACE-A-{stamp}"
    code_b = f"INT-RACE-B-{stamp}"

    ra, rb = race_feat_bridge_off_intent(fresh_client, ha, hb, bridge["id"], code_a, code_b)
    assert ra.status_code == 409, ra.text
    assert rb.status_code == 409, rb.text

    after = [
        r
        for r in fresh_client.get("/api/xchain/lock-intents", headers=ha).json()
        if r["bridge_id"] == bridge["id"]
    ]
    assert len(after) == len(before), "争用双成：正式意图册增号"

    batches = fresh_client.get("/api/xchain/bridge-off/batches", headers=ha).json()
    fought = [b for b in batches if b["intent_code"] in (code_a, code_b)]
    assert len(fought) == 1, "无双锁：桥停用批应恰好一份（败方禁入账/不写占成）"

    contention = fresh_client.get("/api/xchain/bridge-off/contention", headers=ha).json()
    loser = [c for c in contention if c["resource_key"] == MUTEX_KEY and c["action"] == "contended"]
    assert len(loser) == 1, "互斥败阵应恰好留一痕"
    assert "意图号" in loser[0]["reason"]

    active = fresh_client.get("/api/xchain/bridge-off/summary", headers=ha).json()
    assert active["mutex_key"] == MUTEX_KEY
    assert active["write_path"] == "甲"
