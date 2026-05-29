"""
API 라우터 - 비교 분석 (Comparison)
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.company import Company
from app.models.actual_metrics import ActualMetrics

router = APIRouter(prefix="/api/v1/comparison", tags=["comparison"])


@router.get("/ranking")
async def get_ranking(db: AsyncSession = Depends(get_db)):
    """회사 간 순위"""
    result = await db.execute(select(Company))
    companies = result.scalars().all()

    rankings = []
    for company in companies:
        r = await db.execute(
            select(ActualMetrics)
            .where(ActualMetrics.company_id == company.id)
            .order_by(ActualMetrics.period.desc())
            .limit(1)
        )
        latest = r.scalars().first()
        if latest:
            rankings.append({
                "company_id": company.id,
                "company_name": company.company_name,
                "sector": company.sector,
                "csm_balance": float(latest.csm_balance) if latest.csm_balance else 0,
                "insurance_profit": float(latest.insurance_profit) if latest.insurance_profit else 0,
                "kics_ratio": float(latest.kics_ratio) if latest.kics_ratio else 0,
                "roe": float(latest.roe) if latest.roe else 0,
                "net_income": float(latest.net_income) if latest.net_income else 0,
            })

    rankings.sort(key=lambda x: x["csm_balance"], reverse=True)
    for i, r in enumerate(rankings):
        r["rank"] = i + 1

    return rankings


@router.get("/radar")
async def get_radar_data(db: AsyncSession = Depends(get_db)):
    """레이더 차트 데이터 (다차원 비교)"""
    result = await db.execute(select(Company))
    companies = result.scalars().all()

    # 각 지표의 최대값을 구해 정규화
    all_data = []
    for company in companies:
        r = await db.execute(
            select(ActualMetrics)
            .where(ActualMetrics.company_id == company.id)
            .order_by(ActualMetrics.period.desc())
            .limit(1)
        )
        latest = r.scalars().first()
        if latest:
            all_data.append({
                "company_name": company.company_name,
                "sector": company.sector,
                "csm": float(latest.csm_balance) if latest.csm_balance else 0,
                "profit": float(latest.insurance_profit) if latest.insurance_profit else 0,
                "kics": float(latest.kics_ratio) if latest.kics_ratio else 0,
                "roe": float(latest.roe) if latest.roe else 0,
                "income": float(latest.net_income) if latest.net_income else 0,
            })

    if not all_data:
        return []

    # 정규화 (0~100 스케일)
    maxes = {
        "csm": max(d["csm"] for d in all_data) or 1,
        "profit": max(d["profit"] for d in all_data) or 1,
        "kics": max(d["kics"] for d in all_data) or 1,
        "roe": max(d["roe"] for d in all_data) or 1,
        "income": max(d["income"] for d in all_data) or 1,
    }

    for d in all_data:
        d["csm_norm"] = round(d["csm"] / maxes["csm"] * 100, 1)
        d["profit_norm"] = round(d["profit"] / maxes["profit"] * 100, 1)
        d["kics_norm"] = round(d["kics"] / maxes["kics"] * 100, 1)
        d["roe_norm"] = round(d["roe"] / maxes["roe"] * 100, 1)
        d["income_norm"] = round(d["income"] / maxes["income"] * 100, 1)

    return all_data
