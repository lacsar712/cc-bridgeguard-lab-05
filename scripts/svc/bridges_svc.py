"""跨链桥路由配置。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from auth import current_user, require_roles
from bridge_off_svc import accepts_new_intents, intent_admission
from db import connect, row_to_dict, rows_to_list

router = APIRouter(prefix="/api/xchain/bridges", tags=["bridges"])


def _decorate(row) -> dict:
    data = row_to_dict(row)
    data["accepts_new_intents"] = accepts_new_intents(data["status"])
    data["intent_admission"] = intent_admission(data["status"])
    return data


class BridgeBody(BaseModel):
    bridge_code: str = Field(min_length=2, max_length=32)
    title: str
    src_chain_id: int
    dst_chain_id: int
    daily_cap_wei: str = "0"
    status: str = "open"
    challenge_hours: int = 72
    note: str = ""


@router.get("")
def list_bridges(user=Depends(current_user)):
    with connect() as conn:
        rows = conn.execute(
            "SELECT b.*, sc.display_name src_name, dc.display_name dst_name "
            "FROM bridges b JOIN chains sc ON sc.id=b.src_chain_id "
            "JOIN chains dc ON dc.id=b.dst_chain_id ORDER BY b.id"
        ).fetchall()
        return [_decorate(r) for r in rows]


@router.get("/state-scan")
def state_scan(user=Depends(current_user)):
    """桥态扫描：只核桥态与受理旗标，不并挂起队列。"""
    with connect() as conn:
        rows = rows_to_list(conn.execute("SELECT * FROM bridges ORDER BY id").fetchall())
        bridges = [
            {
                "id": r["id"],
                "bridge_code": r["bridge_code"],
                "title": r["title"],
                "status": r["status"],
                "accepts_new_intents": accepts_new_intents(r["status"]),
                "intent_admission": intent_admission(r["status"]),
            }
            for r in rows
        ]
        closed = [b for b in bridges if b["status"] == "closed"]
        return {
            "scan_code": f"BSS-{len(bridges):02d}",
            "total": len(bridges),
            "closed_count": len(closed),
            "closed_codes": [b["bridge_code"] for b in closed],
            "bridges": bridges,
        }


@router.post("")
def create_bridge(body: BridgeBody, user=Depends(require_roles("admin"))):
    with connect() as conn:
        if conn.execute("SELECT id FROM bridges WHERE bridge_code=?", (body.bridge_code,)).fetchone():
            raise HTTPException(409, "桥码重复")
        cur = conn.execute(
            "INSERT INTO bridges(bridge_code,title,src_chain_id,dst_chain_id,daily_cap_wei,status,challenge_hours,note)"
            " VALUES(?,?,?,?,?,?,?,?)",
            (
                body.bridge_code,
                body.title,
                body.src_chain_id,
                body.dst_chain_id,
                body.daily_cap_wei,
                body.status,
                body.challenge_hours,
                body.note,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM bridges WHERE id=?", (cur.lastrowid,)).fetchone()
        return _decorate(row)
