"""题面空桩 — 预言机终局 / 合规筛查。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse

from auth import current_user

router = APIRouter(prefix="/api/stubs", tags=["stubs"])


@router.get("")
def list_stubs(user=Depends(current_user)):
    return [
        {
            "key": "oracle_finality_bridge",
            "title": "终局性预言机桥",
            "status": "not_implemented",
            "path": "/api/stubs/oracle_finality_bridge",
        },
        {
            "key": "compliance_screen_bridge",
            "title": "合规筛查桥",
            "status": "not_implemented",
            "path": "/api/stubs/compliance_screen_bridge",
        },
        {
            "key": "bridge_off_shadow_migrate",
            "title": "停桥意图挂起队列影子迁移（乙写口）",
            "status": "not_implemented",
            "path": "/api/stubs/bridge_off_shadow_migrate",
        },
    ]


@router.api_route("/oracle_finality_bridge", methods=["GET", "POST"])
def oracle_finality_bridge(user=Depends(current_user)):
    return JSONResponse(
        status_code=501,
        content={"detail": "oracle_finality_bridge 空桩未实现", "stub": "oracle_finality_bridge"},
    )


@router.api_route("/compliance_screen_bridge", methods=["GET", "POST"])
def compliance_screen_bridge(user=Depends(current_user)):
    return JSONResponse(
        status_code=501,
        content={"detail": "compliance_screen_bridge 空桩未实现", "stub": "compliance_screen_bridge"},
    )


@router.api_route("/bridge_off_shadow_migrate", methods=["GET", "POST"])
def bridge_off_shadow_migrate(user=Depends(current_user)):
    return JSONResponse(
        status_code=501,
        content={
            "detail": "乙写口（停桥意图挂起队列影子迁移）空桩未启用，当班只启甲写口",
            "stub": "bridge_off_shadow_migrate",
        },
    )
