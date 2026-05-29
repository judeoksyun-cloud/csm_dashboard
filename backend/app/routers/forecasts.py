"""
API 라우터 - 전망 (Forecasts)
"""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.consensus import Consensus
from app.services.bias_engine import get_current_factors
from app.services.rollforward_engine import calculate_projections

router = APIRouter(prefix="/api/v1/companies", tags=["forecasts"])


@router.get("/{company_id}/forecasts")
async def get_forecasts(company_id: int, db: AsyncSession = Depends(get_db)):
    """전망 컨센서스"""
    result = await db.execute(
        select(Consensus)
        .where(Consensus.company_id == company_id)
        .order_by(Consensus.forecast_year, Consensus.field_name)
    )
    data = result.scalars().all()
    if not data:
        raise HTTPException(status_code=404, detail="전망 데이터 없음")

    grouped = {}
    for c in data:
        year = str(c.forecast_year)
        if year not in grouped:
            grouped[year] = {}
        grouped[year][c.field_name] = {
            "raw_consensus": float(c.raw_consensus) if c.raw_consensus else None,
            "adj_consensus": float(c.adj_consensus) if c.adj_consensus else None,
            "adj_median": float(c.adj_median) if c.adj_median else None,
            "bull": float(c.bull_consensus) if c.bull_consensus else None,
            "bear": float(c.bear_consensus) if c.bear_consensus else None,
            "report_count": c.report_count,
            "avg_discount": float(c.avg_discount) if c.avg_discount else None,
        }
    return {"company_id": company_id, "forecasts": grouped}


@router.get("/{company_id}/forecasts/scenarios")
async def get_scenarios(company_id: int, db: AsyncSession = Depends(get_db)):
    """시나리오별 전망"""
    result = await db.execute(
        select(Consensus)
        .where(Consensus.company_id == company_id)
        .order_by(Consensus.forecast_year, Consensus.field_name)
    )
    data = result.scalars().all()
    scenarios = []
    for c in data:
        scenarios.append({
            "year": c.forecast_year,
            "field_name": c.field_name,
            "raw": float(c.raw_consensus) if c.raw_consensus else None,
            "base": float(c.adj_consensus) if c.adj_consensus else None,
            "bull": float(c.bull_consensus) if c.bull_consensus else None,
            "bear": float(c.bear_consensus) if c.bear_consensus else None,
            "report_count": c.report_count,
            "avg_discount_rate": float(c.avg_discount) if c.avg_discount else None,
        })
    return scenarios


@router.get("/{company_id}/forecasts/rollforward")
async def get_rollforward(company_id: int, db: AsyncSession = Depends(get_db)):
    """계리적 CSM 롤포워드 전망"""
    data = await calculate_projections(db, company_id, target_years=3)
    if not data:
        raise HTTPException(status_code=404, detail="롤포워드 데이터 계산 불가")
    return {"company_id": company_id, "rollforward": data}


@router.get("/{company_id}/bias-correction")
async def get_bias_correction(company_id: int, db: AsyncSession = Depends(get_db)):
    """편향 보정 상세"""
    factors = get_current_factors()

    result = await db.execute(
        select(Consensus)
        .where(Consensus.company_id == company_id)
        .order_by(Consensus.forecast_year)
    )
    data = result.scalars().all()

    corrections = []
    for c in data:
        field = c.field_name
        if field in factors:
            corrections.append({
                "year": c.forecast_year,
                "field_name": field,
                "field_bias": factors[field],
                "raw_value": float(c.raw_consensus) if c.raw_consensus else None,
                "adjusted_value": float(c.adj_consensus) if c.adj_consensus else None,
                "total_discount_rate": float(c.avg_discount) if c.avg_discount else None,
            })

    return {"company_id": company_id, "bias_factors": factors, "corrections": corrections}
