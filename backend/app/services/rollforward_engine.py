"""
Module: 계리적 CSM 롤포워드(Roll-forward) 엔진
기말 CSM = 기시 CSM + 신계약 CSM + 이자부리 - CSM 상각 + CSM 조정
"""
from typing import List, Dict, Any
from app.models.actual_metrics import ActualMetrics
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

def calculate_historical_ratios(actuals: List[ActualMetrics]) -> Dict[str, float]:
    """
    과거 실적을 바탕으로 이자부리율과 상각률의 평균(기시 CSM 대비)을 계산합니다.
    """
    if not actuals or len(actuals) < 2:
        return {"interest_rate": 0.035, "amort_rate": 0.085, "avg_new_biz": 1.5, "avg_adj": 0.0}

    # 연도순으로 정렬 (오름차순)
    sorted_actuals = sorted([a for a in actuals if "A" in a.period], key=lambda x: x.period)
    
    interest_rates = []
    amort_rates = []
    new_biz_list = []
    adj_list = []

    # 기시 CSM은 이전 연도의 기말 CSM
    for i in range(1, len(sorted_actuals)):
        prev = sorted_actuals[i-1]
        curr = sorted_actuals[i]
        
        beg_csm = float(prev.csm_balance) if prev.csm_balance else 0
        if beg_csm <= 0:
            continue
            
        interest = float(curr.csm_interest) if curr.csm_interest else 0
        amort = float(curr.csm_amort) if curr.csm_amort else 0
        new_biz = float(curr.csm_new_biz) if curr.csm_new_biz else 0
        adj = float(curr.csm_adjustment) if curr.csm_adjustment else 0
        
        interest_rates.append(interest / beg_csm)
        amort_rates.append(amort / beg_csm)
        new_biz_list.append(new_biz)
        adj_list.append(adj)

    return {
        "interest_rate": sum(interest_rates) / len(interest_rates) if interest_rates else 0.035,
        "amort_rate": sum(amort_rates) / len(amort_rates) if amort_rates else 0.085,
        "avg_new_biz": sum(new_biz_list) / len(new_biz_list) if new_biz_list else 1.5,
        "avg_adj": sum(adj_list) / len(adj_list) if adj_list else 0.0
    }

def project_rollforward(
    start_year: int, 
    years_to_project: int, 
    last_actual: ActualMetrics, 
    ratios: Dict[str, float]
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Base 및 Worst 시나리오에 대해 향후 N년의 CSM 롤포워드를 추정합니다.
    """
    base_projections = []
    worst_projections = []
    
    current_base_csm = float(last_actual.csm_balance) if last_actual.csm_balance else 0
    current_worst_csm = current_base_csm
    
    int_rate = ratios["interest_rate"]
    amt_rate = ratios["amort_rate"]
    avg_new = ratios["avg_new_biz"]
    avg_adj = ratios["avg_adj"]

    for year in range(start_year, start_year + years_to_project):
        # Base 시나리오 가정: 신계약 유지, 조정액 평균 수준
        base_new_biz = avg_new * 1.05  # 매년 5% 성장 가정
        base_adj = avg_adj
        base_int = current_base_csm * int_rate
        base_amt = current_base_csm * amt_rate
        base_end = current_base_csm + base_new_biz + base_int - base_amt + base_adj
        
        base_projections.append({
            "year": f"{year}E",
            "scenario": "Base",
            "beg_csm": round(current_base_csm, 4),
            "new_biz": round(base_new_biz, 4),
            "interest": round(base_int, 4),
            "adjustment": round(base_adj, 4),
            "amort": round(base_amt, 4),
            "end_csm": round(base_end, 4),
            "rationale": f"기시({current_base_csm:.1f}) + 신계약({base_new_biz:.1f}) + 이자부리({base_int:.1f}) + 조정({base_adj:.1f}) - 상각({base_amt:.1f}) = 기말({base_end:.1f}) (상각률: {amt_rate*100:.1f}%, 신계약 5%성장)"
        })
        current_base_csm = base_end
        avg_new = base_new_biz  # 다음 연도 성장을 위해 업데이트

        # Worst 시나리오 가정: 신계약 감소, 대규모 마이너스 조정(Big Bath)
        worst_new_biz = ratios["avg_new_biz"] * 0.90  # 성장 꺾임
        worst_adj = - (current_worst_csm * 0.05)  # 기시 CSM의 5% 규모의 대규모 가정 변경 손실 발생
        worst_int = current_worst_csm * int_rate
        worst_amt = current_worst_csm * amt_rate
        worst_end = current_worst_csm + worst_new_biz + worst_int + worst_adj - worst_amt
        
        worst_projections.append({
            "year": f"{year}E",
            "scenario": "Worst",
            "beg_csm": round(current_worst_csm, 4),
            "new_biz": round(worst_new_biz, 4),
            "interest": round(worst_int, 4),
            "adjustment": round(worst_adj, 4),
            "amort": round(worst_amt, 4),
            "end_csm": round(worst_end, 4),
            "rationale": f"기시({current_worst_csm:.1f}) + 신계약({worst_new_biz:.1f}) + 이자부리({worst_int:.1f}) + 대규모조정({worst_adj:.1f}) - 상각({worst_amt:.1f}) = 기말({worst_end:.1f}) (계리적 최적가정 보수적 변경 반영)"
        })
        current_worst_csm = worst_end

    return {
        "Base": base_projections,
        "Worst": worst_projections
    }

async def calculate_projections(db: AsyncSession, company_id: int, target_years: int = 3) -> Dict[str, Any]:
    """
    DB에서 실적 데이터를 조회하여 롤포워드 전망을 계산합니다.
    """
    q = select(ActualMetrics).where(
        ActualMetrics.company_id == company_id,
        ActualMetrics.period_type == 'annual'
    ).order_by(ActualMetrics.period)
    
    res = await db.execute(q)
    actuals = list(res.scalars().all())
    
    if not actuals:
        return None
        
    last_actual = actuals[-1]
    
    # 2024A -> 2025
    last_year_str = "".join([c for c in last_actual.period if c.isdigit()])
    start_year = int(last_year_str) + 1 if last_year_str else 2025
    
    ratios = calculate_historical_ratios(actuals)
    projections = project_rollforward(start_year, target_years, last_actual, ratios)
    
    return projections
