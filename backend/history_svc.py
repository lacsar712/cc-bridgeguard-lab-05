"""变更时间线。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("/timeline")
def timeline(user=Depends(current_user), limit: int = Query(100, le=500)):
    with connect() as conn:
        changes = rows_to_list(
            conn.execute(
                "SELECT * FROM change_history ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        )
        audits = rows_to_list(
            conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        )
        return {"changes": changes, "audits": audits}


@router.get("/bridge-off")
def bridge_off_history(user=Depends(current_user), limit: int = Query(100, le=500)):
    """沿革：停用桥拒写留痕，桥停用批与意图号逐条对照。"""
    with connect() as conn:
        batches = rows_to_list(
            conn.execute(
                "SELECT b.batch_code, b.bridge_code, b.intent_code, b.actor, b.reason, b.created_at "
                "FROM bridge_off_batches b ORDER BY b.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        audits = rows_to_list(
            conn.execute(
                "SELECT * FROM audit_logs WHERE action LIKE 'bridge_off.%' ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        return {"write_path": "甲", "batches": batches, "audits": audits}


@router.get("/entity/{entity_type}/{entity_id}")
def entity_history(entity_type: str, entity_id: int, user=Depends(current_user)):
    with connect() as conn:
        return rows_to_list(
            conn.execute(
                "SELECT * FROM change_history WHERE entity_type=? AND entity_id=? ORDER BY id",
                (entity_type, entity_id),
            ).fetchall()
        )