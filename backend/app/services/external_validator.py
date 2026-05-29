"""
Module 4: 외부 데이터 교차 검증
"""
import httpx
from typing import Optional
from app.config import get_settings


async def fetch_ecos_interest_rate() -> Optional[float]:
    """한국은행 ECOS API에서 최신 국고채 10년 금리를 가져옵니다."""
    settings = get_settings()
    if not settings.ECOS_API_KEY:
        return 3.2
    try:
        url = f"{settings.ECOS_BASE_URL}/StatisticSearch/{settings.ECOS_API_KEY}/json/kr/1/1/817Y002/M/202401/202412/010200000"
        async with httpx.AsyncClient() as client:
            response = await client.get(url, timeout=10.0)
            data = response.json()
            rows = data.get("StatisticSearch", {}).get("row", [])
            if rows:
                return float(rows[-1].get("DATA_VALUE", 3.2))
    except Exception:
        pass
    return 3.2


def validate_against_external(forecast: dict, external_data: dict) -> dict:
    """전망 가정을 외부 데이터와 비교하여 낙관도를 추가 점검합니다."""
    flags = []
    assumed_growth = forecast.get("key_assumptions", {}).get("new_business_growth_rate")
    industry_avg = external_data.get("industry_new_business_growth")
    if assumed_growth and industry_avg:
        if assumed_growth > industry_avg * 1.3:
            flags.append(f"신계약 성장률 가정({assumed_growth}%)이 업계 평균({industry_avg}%) 대비 30% 이상 낙관적")

    assumed_rate = forecast.get("key_assumptions", {}).get("interest_rate_assumption")
    market_rate = external_data.get("current_10y_bond_rate")
    if assumed_rate and market_rate:
        if assumed_rate > market_rate + 0.5:
            flags.append(f"금리 가정({assumed_rate}%)이 현재 시장금리({market_rate}%) 대비 50bp 이상 높음")

    return {"external_validation_flags": flags, "flag_count": len(flags)}
