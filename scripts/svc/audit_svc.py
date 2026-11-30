"""审计日志只读。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from auth import current_user
from db import connect, rows_to_list

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("")
def list_audit(
    user=Depends(current_user),
    action: str | None = Query(None),
    limit: int = Query(200, le=500),
):
    with connect() as conn:
        q = "SELECT * FROM audit_logs WHERE 1=1"
        args: list = []
        if action:
            q += " AND action LIKE ?"
            args.append(f"%{action}%")
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        return rows_to_list(conn.execute(q, args).fetchall())


@router.get("/bridge-off")
def list_bridge_off_audit(user=Depends(current_user), limit: int = Query(200, le=500)):
    """审计：停用桥拒写/争用两类动作分开列示，不混写占成。"""
    with connect() as conn:
        rows = rows_to_list(
            conn.execute(
                "SELECT * FROM audit_logs WHERE action LIKE 'bridge_off.%' ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        )
        rejected = [r for r in rows if r["action"] == "bridge_off.reject"]
        contended = [r for r in rows if r["action"] == "bridge_off.contended"]
        return {
            "mutex_key": "桥停意图互斥",
            "rejected": rejected,
            "contended": contended,
            "total": len(rows),
        }
