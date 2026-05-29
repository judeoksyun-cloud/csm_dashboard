"""
Module 1-1: DART API 데이터 수집

금융감독원 DART에서 보험사 재무제표 원본 데이터를 수집하고
IFRS17 계정과목 매핑을 적용하여 보험 계리 지표를 추출합니다.
"""
import httpx
from typing import Optional
from app.config import get_settings


# IFRS17 계정과목 매핑 딕셔너리
ACCOUNT_MAP = {
    "보험계약마진": "csm_balance",
    "보험수익": "insurance_revenue",
    "보험서비스비용": "insurance_service_expense",
    "보험손익": "insurance_profit",
    "투자손익": "investment_profit",
    "당기순이익": "net_income",
    "지급여력비율": "kics_ratio",
    "가용자본": "available_capital",
    "요구자본": "required_capital",
}


async def fetch_dart_financial(corp_code: str, year: str, quarter: str) -> Optional[dict]:
    """
    DART에서 보험사 재무제표 원본 데이터를 가져옵니다.

    Args:
        corp_code: DART 기업고유코드 (8자리)
        year: 사업연도 (e.g., '2024')
        quarter: 보고서 코드
                 '11000'=연간, '11001'=1Q, '11002'=반기, '11003'=3Q

    Returns:
        DART API 응답 JSON 딕셔너리
    """
    settings = get_settings()

    if not settings.DART_API_KEY:
        return None

    url = f"{settings.DART_BASE_URL}/fnlttSinglAcntAll.json"
    params = {
        "crtfc_key": settings.DART_API_KEY,
        "corp_code": corp_code,
        "bsns_year": year,
        "reprt_code": quarter,
        "fs_div": "CFS"  # 연결재무제표
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(url, params=params, timeout=30.0)
            response.raise_for_status()
            return response.json()
        except Exception as e:
            print(f"DART API 호출 오류: {e}")
            return None


def parse_insurance_metrics(dart_data: dict) -> dict:
    """
    DART 원본 데이터에서 보험 계리 지표를 추출합니다.
    IFRS17 항목명 매핑을 적용합니다.

    Args:
        dart_data: DART API 응답 데이터

    Returns:
        파싱된 보험 지표 딕셔너리
    """
    parsed = {}
    for item in dart_data.get("list", []):
        account_nm = item.get("account_nm", "")
        for key, field in ACCOUNT_MAP.items():
            if key in account_nm:
                amount_str = item.get("thstrm_amount", "0")
                # 쉼표 제거 및 숫자 변환
                amount_str = amount_str.replace(",", "")
                try:
                    amount = float(amount_str)
                    if field in ("csm_balance",):
                        parsed[field] = round(amount / 1e12, 2)  # 조원 단위
                    else:
                        parsed[field] = round(amount / 1e8, 0)  # 억원 단위
                except (ValueError, TypeError):
                    pass
    return parsed


async def collect_company_data(corp_code: str, year: str) -> dict:
    """
    특정 회사의 연간/분기별 실적 데이터를 수집합니다.

    Args:
        corp_code: DART 기업고유코드
        year: 사업연도

    Returns:
        파싱된 보험 지표 딕셔너리
    """
    # 연간 데이터 시도
    dart_data = await fetch_dart_financial(corp_code, year, "11000")
    if dart_data and dart_data.get("status") == "000":
        return parse_insurance_metrics(dart_data)
    return {}
