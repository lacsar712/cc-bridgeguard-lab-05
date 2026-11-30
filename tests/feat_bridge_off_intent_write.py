"""失败测甲：停用桥 BRG-L2-05 仍增正式锁定意图即红灯。

口径（甲写口）：停用桥登记新锁定意图须整笔拒写，正式意图册禁止增号，
并留「桥停用批」与意图号对照。
"""
from __future__ import annotations

import time

CLOSED_CODE = "BRG-L2-05"


def _login(client, user="operator", password="mint123"):
    r = client.post("/api/auth/login", json={"username": user, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


def _closed_bridge(client, headers):
    rows = client.get("/api/xchain/bridges", headers=headers).json()
    return next(r for r in rows if r["bridge_code"] == CLOSED_CODE)


def _intents_for(client, headers, bridge_id):
    rows = client.get("/api/xchain/lock-intents", headers=headers).json()
    return [r for r in rows if r["bridge_id"] == bridge_id]


def test_closed_bridge_rejects_new_lock_intent(fresh_client):
    """停用桥新增锁定意图必须整笔拒写，正式册零增。"""
    h = _login(fresh_client)
    bridge = _closed_bridge(fresh_client, h)
    assert bridge["status"] == "closed"
    assert bridge["accepts_new_intents"] is False

    before = _intents_for(fresh_client, h, bridge["id"])
    code = f"INT-OFF-W-{int(time.time() * 1000)}"
    r = fresh_client.post(
        "/api/xchain/lock-intents",
        headers=h,
        json={
            "intent_code": code,
            "bridge_id": bridge["id"],
            "src_chain_id": 1,
            "asset_symbol": "WETH",
            "amount_wei": "1000000000000000000",
            "depositor": "0xoff",
        },
    )
    assert r.status_code == 409, r.text

    after = _intents_for(fresh_client, h, bridge["id"])
    assert len(after) == len(before), "停用桥仍增正式锁定意图"
    all_intents = fresh_client.get("/api/xchain/lock-intents", headers=h).json()
    assert not any(i["intent_code"] == code for i in all_intents), "意图号仍入正式册"

    batches = fresh_client.get("/api/xchain/bridge-off/batches", headers=h).json()
    matched = [b for b in batches if b["intent_code"] == code]
    assert len(matched) == 1, "拒写未留桥停用批"
    assert matched[0]["bridge_code"] == CLOSED_CODE
    assert matched[0]["batch_code"].startswith("BOB-")

    # 沿革服务与审计服务须能按桥停用批/意图号对照取回，且拒写与争用分列。
    hist = fresh_client.get("/api/history/bridge-off", headers=h).json()
    assert hist["write_path"] == "甲"
    assert any(b["intent_code"] == code for b in hist["batches"])
    audit = fresh_client.get("/api/audit/bridge-off", headers=h).json()
    assert audit["mutex_key"] == "桥停意图互斥"
    assert any(r["target"] == code for r in audit["rejected"])


def test_open_bridge_still_accepts_intent(fresh_client):
    """闸口只打停用桥，开放桥登记不受影响。"""
    h = _login(fresh_client)
    rows = fresh_client.get("/api/xchain/bridges", headers=h).json()
    open_bridge = next(r for r in rows if r["status"] == "open")
    assert open_bridge["accepts_new_intents"] is True

    code = f"INT-OPEN-W-{int(time.time() * 1000)}"
    r = fresh_client.post(
        "/api/xchain/lock-intents",
        headers=h,
        json={
            "intent_code": code,
            "bridge_id": open_bridge["id"],
            "src_chain_id": 1,
            "asset_symbol": "WETH",
            "amount_wei": "1",
            "depositor": "0xopen",
        },
    )
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "draft"


def test_shift_write_port_is_single_across_sessions(fresh_client):
    """当班唯一写口：后台会话代初批后，另一会话只记争用痕、不再记成功。"""
    h_op = _login(fresh_client, "operator", "mint123")
    h_admin = _login(fresh_client, "admin", "bridge123")
    bridge = _closed_bridge(fresh_client, h_op)

    code_op = f"INT-SEQ-OP-{int(time.time() * 1000)}"
    code_admin = f"INT-SEQ-ADMIN-{int(time.time() * 1000)}"
    for h, code in ((h_op, code_op), (h_admin, code_admin)):
        r = fresh_client.post(
            "/api/xchain/lock-intents",
            headers=h,
            json={
                "intent_code": code,
                "bridge_id": bridge["id"],
                "src_chain_id": 1,
                "asset_symbol": "WETH",
                "amount_wei": "1",
                "depositor": "0xseq",
            },
        )
        assert r.status_code == 409, r.text

    batches = fresh_client.get("/api/xchain/bridge-off/batches", headers=h_op).json()
    matched = [b for b in batches if b["intent_code"] in (code_op, code_admin)]
    assert len(matched) == 1, "双会话都记成功（违当班唯一写口）"
    assert matched[0]["actor"] == "operator"

    contention = fresh_client.get("/api/xchain/bridge-off/contention", headers=h_op).json()
    loser = [c for c in contention if c["action"] == "contended"]
    assert len(loser) == 1
    assert loser[0]["holder"] == "admin"
    assert loser[0]["intent_code"] == code_admin

    intents = fresh_client.get("/api/xchain/lock-intents", headers=h_op).json()
    assert not any(i["intent_code"] in (code_op, code_admin) for i in intents)


def test_closed_bridge_draft_cannot_be_locked_on_origin(fresh_client):
    """停用桥上的既有草案也不得再挂原链：同一甲写口闸。"""
    h = _login(fresh_client)
    bridge = _closed_bridge(fresh_client, h)
    # 直接落一条停用桥草案（模拟停桥前入库），再尝试锁定原链。
    import db as dbmod

    with dbmod.connect() as conn:
        cur = conn.execute(
            "INSERT INTO lock_intents(intent_code,bridge_id,src_chain_id,asset_symbol,amount_wei,"
            "depositor,status,locked_at,dst_recipient,note) VALUES(?,?,?,?,?,?,?,?,?,?)",
            ("INT-LEGACY-DRAFT", bridge["id"], 1, "WETH", "1", "0xold", "draft", None, "", ""),
        )
        conn.commit()
        intent_id = cur.lastrowid

    r = fresh_client.post(f"/api/xchain/lock-intents/{intent_id}/lock", headers=h)
    assert r.status_code == 409, r.text
    detail = fresh_client.get(f"/api/xchain/lock-intents/{intent_id}", headers=h).json()
    assert detail["status"] == "draft", "停用桥草案仍被挂原链"
