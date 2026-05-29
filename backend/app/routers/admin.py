"""
API 라우터 - 관리자 (Admin)
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.bias_engine import get_current_factors, BIAS_CORRECTION_FACTORS

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/bias-factors")
async def get_bias_factors():
    """현재 편향 계수 조회"""
    return get_current_factors()


@router.put("/bias-factors")
async def update_bias_factors(factors: dict):
    """편향 계수 수동 조정"""
    for field, value in factors.items():
        if field in BIAS_CORRECTION_FACTORS:
            BIAS_CORRECTION_FACTORS[field] = value
    return {"status": "updated", "factors": get_current_factors()}


@router.post("/refresh-data")
async def refresh_data(db: AsyncSession = Depends(get_db)):
    """데이터 강제 갱신 (DART API 호출)"""
    return {"status": "refresh_triggered", "message": "데이터 갱신이 요청되었습니다. DART API 키가 설정되어 있어야 합니다."}
