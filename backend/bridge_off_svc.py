"""桥停用禁止新锁定意图 —— 甲写口闸案。

当班只启甲写口：停用桥登记新锁定意图整笔拒写、正式意图册禁止增号，
并留「桥停用批」与意图号对照。当班唯一写口由「桥停意图互斥」占位：
首个拒写会话记批入册，其后任何会话（并发或先后）败阵只记争用痕，
禁双会话都记成功。乙写口（挂起影子迁移）以空桩隔离，当班不得与甲混用。
"""
from __future__ import annotations

import os
import sqlite3
import threading
import time

from fastapi import APIRouter, Depends, HTTPException

from auth import current_user
from db import audit, connect, record_change, rows_to_list

MUTEX_KEY = "桥停意图互斥"
WRITE_PATH = "甲"

# 同进程内串行化停用桥写口判定；数据库 mutex 行才是跨进程的当班记录。
_PROCESS_GUARD = threading.Lock()

router = APIRouter(prefix="/api/xchain/bridge-off", tags=["bridge-off"])


def accepts_new_intents(status: str) -> bool:
    return status != "closed"


def intent_admission(status: str) -> str:
    return "blocked" if status == "closed" else "open"


def _trace_code() -> str:
    return f"BOC-{int(time.time() * 1000) % 10_000_000:07d}-{os.urandom(2).hex().upper()}"


def _batch_code() -> str:
    return f"BOB-{int(time.time() * 1000) % 10_000_000:07d}-{os.urandom(2).hex().upper()}"


def _claim_mutex(conn: sqlite3.Connection, holder: str) -> bool:
    """当班唯一写口：同持有者可重复拒写，他人持有时败阵只记痕。"""
    for _ in range(20):
        try:
            conn.execute(
                "INSERT INTO bridge_off_mutex(resource_key,holder,acquired_at) VALUES(?,?,?)",
                (MUTEX_KEY, holder, time.time()),
            )
            return True
        except sqlite3.IntegrityError:
            row = conn.execute(
                "SELECT holder FROM bridge_off_mutex WHERE resource_key=?", (MUTEX_KEY,)
            ).fetchone()
            return bool(row) and row["holder"] == holder
        except sqlite3.OperationalError:
            time.sleep(0.05)
    return False


def _write_trace(
    conn: sqlite3.Connection,
    holder: str,
    action: str,
    intent_code: str,
    reason: str,
) -> None:
    conn.execute(
        "INSERT INTO bridge_off_contention(trace_code,resource_key,holder,action,intent_code,reason,created_at)"
        " VALUES(?,?,?,?,?,?,?)",
        (_trace_code(), MUTEX_KEY, holder, action, intent_code, reason, time.time()),
    )


def guard_bridge_off_intent(
    conn: sqlite3.Connection,
    bridge: sqlite3.Row,
    intent_code: str,
    actor: str,
) -> None:
    """停用桥新意图：整笔拒写并抛 409，正式意图册零增。

    当班只认一个写口：首个拒写会话记桥停用批并占「桥停意图互斥」；
    其后任何会话（并发或先后）一律败阵，只记争用痕、不入正式册，
    禁双会话都记成功，也禁把占位写成总览高亮。
    """
    if bridge["status"] != "closed":
        return
    bridge_code = bridge["bridge_code"]
    base = f"桥 {bridge_code} 已停用，禁止新锁定意图"
    with _PROCESS_GUARD:
        if _claim_mutex(conn, actor):
            batch = _batch_code()
            conn.execute(
                "INSERT INTO bridge_off_batches(batch_code,bridge_id,bridge_code,intent_code,actor,reason,created_at)"
                " VALUES(?,?,?,?,?,?,?)",
                (batch, bridge["id"], bridge_code, intent_code, actor, f"{base}；整笔拒写", time.time()),
            )
            _write_trace(
                conn,
                actor,
                "acquired",
                intent_code,
                f"{base}；当班写口占位，意图号 {intent_code} 对照桥停用批 {batch}",
            )
            audit(conn, actor, "bridge_off.reject", intent_code, f"{bridge_code} 停用拒写，批 {batch}")
            record_change(conn, "bridges", bridge["id"], "intent_admission", "open", "blocked", actor)
            conn.commit()
            raise HTTPException(
                409,
                f"桥 {bridge_code} 已停用：新锁定意图整笔拒写；留桥停用批 {batch}（意图号 {intent_code}）",
            )

        holder = conn.execute(
            "SELECT holder FROM bridge_off_mutex WHERE resource_key=?", (MUTEX_KEY,)
        ).fetchone()
        held_by = holder["holder"] if holder else "他班"
        _write_trace(
            conn,
            actor,
            "contended",
            intent_code,
            f"{base}；{MUTEX_KEY} 由 {held_by} 持有时班写口，败阵仅记痕，意图号 {intent_code} 不入正式册",
        )
        audit(conn, actor, "bridge_off.contended", intent_code, MUTEX_KEY)
        conn.commit()
        raise HTTPException(
            409,
            f"桥 {bridge_code} 已停用：新锁定意图整笔拒写；{MUTEX_KEY} 由 {held_by} 持有，败方仅记痕",
        )


@router.get("/batches")
def list_batches(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(
            conn.execute("SELECT * FROM bridge_off_batches ORDER BY id DESC").fetchall()
        )


@router.get("/contention")
def list_contention(user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(
            conn.execute("SELECT * FROM bridge_off_contention ORDER BY id DESC").fetchall()
        )


@router.get("/summary")
def summary(user=Depends(current_user)):
    with connect() as conn:
        held = conn.execute(
            "SELECT holder, acquired_at FROM bridge_off_mutex WHERE resource_key=?", (MUTEX_KEY,)
        ).fetchone()
        batches = conn.execute("SELECT COUNT(*) c FROM bridge_off_batches").fetchone()["c"]
        contended = conn.execute(
            "SELECT COUNT(*) c FROM bridge_off_contention WHERE action='contended'"
        ).fetchone()["c"]
        return {
            "mutex_key": MUTEX_KEY,
            "write_path": WRITE_PATH,
            "shift_writer": held["holder"] if held else None,
            "batches": batches,
            "contended": contended,
            "shadow_pending_enabled": False,
        }
