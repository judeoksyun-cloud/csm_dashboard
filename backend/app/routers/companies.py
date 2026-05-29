"""
API 라우터 - 보험사 (Companies)

단위 체계:
  DB 저장: 백만원 (Million KRW) - dart_agent.py 참고
  API 응답:
    CSM 관련: 조원 (Trillion KRW) = DB값 / 1,000,000
    손익/자본: 억원 (100M KRW)   = DB값 / 100
    K-ICS: % (그대로), 자본금액은 억원 = DB값 / 100
"""
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func as sql_func
from typing import List, Optional
from app.database import get_db
from app.models.company import Company
from app.models.actual_metrics import ActualMetrics
from app.models.consensus import Consensus
from app.schemas.company import CompanyResponse, CompanyWithMetrics
from app.schemas.metrics import MetricsResponse, CSMTimeSeries, KICSData, PnLData
from app.services.dart_agent import run_sync_agent, sync_state

router = APIRouter(prefix="/api/v1/companies", tags=["companies"])

# ── 단위 변환 헬퍼 ──────────────────────────────────────────────────────────
def to_trillion(val_million) -> Optional[float]:
    """백만원 → 조원 (÷ 1,000,000)"""
    if val_million is None:
        return None
    try:
        return round(float(val_million) / 1_000_000, 6)
    except (TypeError, ValueError):
        return None

def to_billion(val_million) -> Optional[float]:
    """백만원 → 억원 (÷ 100)"""
    if val_million is None:
        return None
    try:
        return round(float(val_million) / 100, 2)
    except (TypeError, ValueError):
        return None

def safe_float(val) -> Optional[float]:
    if val is None:
        return None
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


@router.get("", response_model=List[CompanyResponse])
async def list_companies(db: AsyncSession = Depends(get_db)):
    """커버리지 보험사 목록"""
    result = await db.execute(select(Company).order_by(Company.sector, Company.company_name))
    return result.scalars().all()


@router.post("/sync")
async def sync_dart_metrics(background_tasks: BackgroundTasks, company_id: int = None):
    """(에이전트) DART 정밀 공시값 동기화 (company_id 지정 시 개별 동기화)"""
    if sync_state.get("is_running"):
        return {"message": "이미 동기화가 진행 중입니다."}
    background_tasks.add_task(run_sync_agent, target_company_id=company_id)
    target_msg = f"{company_id}번 회사" if company_id else "전체 회사"
    return {"message": f"{target_msg} DART 동기화 에이전트가 백그라운드에서 시작되었습니다."}


@router.get("/sync/status")
async def get_sync_status():
    """현재 동기화 진행 상태 조회"""
    return sync_state


@router.post("/sync/stop")
async def stop_sync_agent():
    """동기화 강제 중지"""
    if sync_state.get("is_running"):
        sync_state["is_running"] = False
        return {"message": "동기화 중지 요청이 접수되었습니다."}
    return {"message": "현재 진행 중인 동기화가 없습니다."}


@router.get("/{company_id}/metrics")
async def get_company_metrics(company_id: int, db: AsyncSession = Depends(get_db)):
    """회사별 핵심 지표 (최신 실적 + YoY 변화)"""
    result = await db.execute(
        select(ActualMetrics)
        .where(ActualMetrics.company_id == company_id)
        .order_by(ActualMetrics.period.desc())
        .limit(3)
    )
    metrics = result.scalars().all()
    if not metrics:
        raise HTTPException(status_code=404, detail="데이터 없음")

    latest = metrics[0]
    prev = metrics[1] if len(metrics) > 1 else None

    def yoy(curr, prv):
        if curr is not None and prv is not None and prv != 0:
            return round((curr - prv) / abs(prv) * 100, 1)
        return None

    # 단위 변환: DB(백만원) → API(조원/억원)
    csm_latest  = to_trillion(latest.csm_balance)
    csm_prev    = to_trillion(prev.csm_balance) if prev else None
    prf_latest  = to_billion(latest.insurance_profit)
    prf_prev    = to_billion(prev.insurance_profit) if prev else None
    inc_latest  = to_billion(latest.net_income)
    inc_prev    = to_billion(prev.net_income) if prev else None
    kics_latest = safe_float(latest.kics_ratio)
    kics_prev   = safe_float(prev.kics_ratio) if prev else None

    return {
        "company_id": company_id,
        "period": latest.period,
        "csm_balance":       csm_latest,
        "csm_new_biz":       to_trillion(latest.csm_new_biz),
        "csm_amort":         to_trillion(latest.csm_amort),
        "insurance_profit":  prf_latest,
        "investment_profit": to_billion(latest.investment_profit),
        "net_income":        inc_latest,
        "kics_ratio":        kics_latest,
        "roe":               safe_float(latest.roe),
        "yoy": {
            "csm_balance":      yoy(csm_latest, csm_prev),
            "insurance_profit": yoy(prf_latest, prf_prev),
            "kics_ratio":       round(kics_latest - kics_prev, 1) if kics_latest and kics_prev else None,
            "net_income":       yoy(inc_latest, inc_prev),
        } if prev else {}
    }


@router.get("/{company_id}/csm")
async def get_csm_data(company_id: int, db: AsyncSession = Depends(get_db)):
    """CSM 상세 데이터 (추이 + 워터폴) — 단위: 조원"""
    result = await db.execute(
        select(ActualMetrics)
        .where(ActualMetrics.company_id == company_id)
        .order_by(ActualMetrics.period)
    )
    actuals = result.scalars().all()

    result2 = await db.execute(
        select(Consensus)
        .where(Consensus.company_id == company_id, Consensus.field_name == "csm_balance")
        .order_by(Consensus.forecast_year)
    )
    forecasts = result2.scalars().all()

    time_series = []
    for a in actuals:
        time_series.append({
            "period": a.period,
            "actual": to_trillion(a.csm_balance),
            "forecast_base": None, "forecast_bull": None, "forecast_bear": None,
            "is_forecast": False,
        })
    for f in forecasts:
        time_series.append({
            "period": f"{f.forecast_year}E",
            "actual": None,
            "forecast_base": safe_float(f.adj_consensus),
            "forecast_bull": safe_float(f.bull_consensus),
            "forecast_bear": safe_float(f.bear_consensus),
            "is_forecast": True,
        })

    # 워터폴: 모든 연도 (조원 단위)
    historical_waterfalls = []
    for i, curr in enumerate(actuals):
        prev_a = actuals[i - 1] if i > 0 else None
        opening = to_trillion(prev_a.csm_balance) if prev_a and prev_a.csm_balance else (
            (to_trillion(curr.csm_balance) or 0)
            - (to_trillion(curr.csm_new_biz) or 0)
            - (to_trillion(curr.csm_interest) or 0)
            - (to_trillion(curr.csm_adjustment) or 0)
            + (to_trillion(curr.csm_amort) or 0)
        )
        historical_waterfalls.append({
            "period":          curr.period,
            "opening_balance": opening,
            "new_business":    to_trillion(curr.csm_new_biz) or 0,
            "interest":        to_trillion(curr.csm_interest) or 0,
            "adjustment":      to_trillion(curr.csm_adjustment) or 0,
            "amortization":   -(to_trillion(curr.csm_amort) or 0),
            "closing_balance": to_trillion(curr.csm_balance) or 0,
            "product_breakdown": curr.csm_product_breakdown,
        })

    return {"time_series": time_series, "historical_waterfalls": historical_waterfalls}


@router.get("/{company_id}/kics")
async def get_kics_data(company_id: int, db: AsyncSession = Depends(get_db)):
    """K-ICS 데이터 — 비율: %, 자본: 억원"""
    result = await db.execute(
        select(ActualMetrics)
        .where(ActualMetrics.company_id == company_id)
        .order_by(ActualMetrics.period)
    )
    actuals = result.scalars().all()

    return [
        {
            "period":            a.period,
            "kics_ratio":        safe_float(a.kics_ratio),
            "available_capital": to_billion(a.available_capital),
            "required_capital":  to_billion(a.required_capital),
            "regulatory_minimum": 150.0,
        }
        for a in actuals
    ]


@router.get("/{company_id}/pnl")
async def get_pnl_data(company_id: int, db: AsyncSession = Depends(get_db)):
    """손익 데이터 — 단위: 억원"""
    result = await db.execute(
        select(ActualMetrics)
        .where(ActualMetrics.company_id == company_id)
        .order_by(ActualMetrics.period)
    )
    actuals = result.scalars().all()

    return [
        {
            "period":                   a.period,
            "insurance_revenue":        to_billion(a.insurance_revenue),
            "insurance_service_expense": to_billion(a.insurance_service_expense),
            "insurance_profit":         to_billion(a.insurance_profit),
            "investment_profit":        to_billion(a.investment_profit),
            "net_income":               to_billion(a.net_income),
        }
        for a in actuals
    ]
