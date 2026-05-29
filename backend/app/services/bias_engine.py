"""
Module 3: 낙관 편향 보정 엔진

애널리스트 리포트의 구조적 낙관 편향을 정량적으로 보정합니다.
- 항목별 기본 보정계수
- 전망 기간별 추가 할인 (불확실성 증가 반영)
- 리포트 낙관 편향 점수별 추가 할인
- IQR 기반 이상치 제거 + 컨센서스 집계
- EMA 기반 편향 계수 자동 업데이트
"""
import numpy as np
from typing import Optional


# 초기값: 문헌 기반 업계 평균 편향 계수
# 데이터 축적 후 실적-전망 오차 분석으로 자동 갱신
BIAS_CORRECTION_FACTORS = {
    "csm_balance":       0.93,   # CSM 전망: 평균 7% 상향 편향
    "csm_new_business":  0.88,   # 신계약 CSM: 평균 12% 상향 편향 (가장 큼)
    "insurance_profit":  0.91,   # 보험손익: 평균 9% 상향 편향
    "investment_profit": 0.95,   # 투자손익: 금리 가정 편향 5%
    "net_income":        0.90,   # 당기순이익: 평균 10% 상향 편향
    "kics_ratio":        0.97,   # K-ICS: 규제수치로 편향 작음
}

# 전망 기간별 추가 할인 (불확실성 증가 반영)
HORIZON_DISCOUNT = {
    1: 1.000,   # 당해 연도 (할인 없음)
    2: 0.970,   # 1년 후 (3% 추가 할인)
    3: 0.940,   # 2년 후 (6% 추가 할인)
}

# 리포트 낙관 편향 점수별 추가 할인
OPTIMISM_SCORE_DISCOUNT = {
    1: 1.000,   # 중립적 리포트
    2: 0.985,
    3: 0.970,   # 보통 수준 낙관
    4: 0.955,
    5: 0.940,   # 매우 낙관적 리포트
}


def apply_bias_correction(
    raw_value: float,
    field: str,
    forecast_year: int,
    base_year: int,
    optimism_score: int
) -> dict:
    """
    원본 전망치에 낙관 편향 보정을 적용합니다.

    Args:
        raw_value: 원본 전망치
        field: 항목명 (csm_balance, insurance_profit 등)
        forecast_year: 전망 대상 연도
        base_year: 기준 연도
        optimism_score: 리포트 낙관 편향 점수 (1~5)

    Returns:
        보정 결과 딕셔너리 (raw, base, bull, bear, 보정계수 상세)
    """
    horizon = forecast_year - base_year + 1
    horizon_discount = HORIZON_DISCOUNT.get(min(horizon, 3), 0.94)
    field_coeff = BIAS_CORRECTION_FACTORS.get(field, 0.92)
    optimism_discount = OPTIMISM_SCORE_DISCOUNT.get(optimism_score, 0.97)

    adjusted_base = raw_value * field_coeff * horizon_discount * optimism_discount

    return {
        "raw": raw_value,
        "base": round(adjusted_base, 2),                      # Base 시나리오 (50%)
        "bull": round(adjusted_base * 1.08, 2),               # Bull 시나리오 (25%)
        "bear": round(adjusted_base * 0.90, 2),               # Bear 시나리오 (25%)
        "total_discount_rate": round(
            (1 - field_coeff * horizon_discount * optimism_discount) * 100, 1
        ),
        "applied_coefficients": {
            "field_bias": field_coeff,
            "horizon_discount": horizon_discount,
            "optimism_discount": optimism_discount
        }
    }


def build_consensus(reports: list, field: str, year: str, base_year: int = 2025) -> Optional[dict]:
    """
    복수의 리포트에서 보정된 컨센서스를 집계합니다.
    이상치(IQR 기준)는 제외하고 중간값 중심으로 집계합니다.

    Args:
        reports: 파싱된 리포트 딕셔너리 리스트
        field: 집계 대상 항목명
        year: 전망 연도 문자열 (e.g., "2025E")
        base_year: 기준 연도

    Returns:
        컨센서스 집계 결과 딕셔너리
    """
    raw_values = []
    adjusted_values = []

    for report in reports:
        forecasts = report.get("forecasts", {})
        raw = forecasts.get(year, {}).get(field)
        if raw is None:
            continue

        optimism_score = report.get("optimism_signals", {}).get("optimism_score", 3)

        adj = apply_bias_correction(
            raw_value=raw,
            field=field,
            forecast_year=int(year[:4]),
            base_year=base_year,
            optimism_score=optimism_score
        )
        raw_values.append(raw)
        adjusted_values.append(adj["base"])

    if not adjusted_values:
        return None

    arr = np.array(adjusted_values)

    # IQR 기반 이상치 제거
    q1, q3 = np.percentile(arr, [25, 75])
    iqr = q3 - q1
    filtered = [v for v in adjusted_values if q1 - 1.5 * iqr <= v <= q3 + 1.5 * iqr]

    if not filtered:
        filtered = adjusted_values  # 모두 이상치면 전체 사용

    filtered_arr = np.array(filtered)
    raw_arr = np.array(raw_values)

    return {
        "raw_consensus":      round(float(np.mean(raw_arr)), 2),
        "adjusted_consensus": round(float(np.mean(filtered_arr)), 2),
        "adjusted_median":    round(float(np.median(filtered_arr)), 2),
        "bull":               round(float(np.percentile(filtered_arr, 75) * 1.05), 2),
        "bear":               round(float(np.percentile(filtered_arr, 25) * 0.95), 2),
        "report_count":       len(filtered),
        "avg_discount_rate":  round(
            float((1 - np.mean(filtered_arr) / np.mean(raw_arr)) * 100), 1
        ) if np.mean(raw_arr) != 0 else 0,
    }


def update_bias_factors(
    actual_value: float,
    consensus_raw: float,
    field: str,
    company: str
) -> dict:
    """
    실제 공시 실적과 전망치를 비교하여 편향 계수를 업데이트합니다.
    지수 이동 평균(EMA) 방식으로 점진적 업데이트합니다.

    Args:
        actual_value: 실제 공시 실적
        consensus_raw: 원본 전망 컨센서스
        field: 항목명
        company: 회사명

    Returns:
        업데이트 결과 딕셔너리
    """
    ALPHA = 0.3  # 학습률 (최근 데이터 가중치)

    if consensus_raw == 0:
        return {"error": "consensus_raw is zero"}

    actual_bias = actual_value / consensus_raw
    current_factor = BIAS_CORRECTION_FACTORS.get(field, 0.92)
    new_factor = ALPHA * actual_bias + (1 - ALPHA) * current_factor

    BIAS_CORRECTION_FACTORS[field] = round(new_factor, 3)

    return {
        "field": field,
        "company": company,
        "old_factor": current_factor,
        "new_factor": round(new_factor, 3),
        "this_quarter_bias": round(actual_bias, 4)
    }


def get_current_factors() -> dict:
    """현재 편향 보정 계수 반환"""
    return BIAS_CORRECTION_FACTORS.copy()
