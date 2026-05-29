# 보험사 계리 대시보드 & 전망 시스템 — LLM 구현 지시 프롬프트

---

## [SYSTEM ROLE]

당신은 보험 계리 도메인 전문 AI 시스템입니다.  
국내 보험사들의 공시 재무데이터와 증권사 애널리스트 리포트를 수집·분석하여,  
계리 핵심 지표(CSM, K-ICS, 보험손익 등)를 대시보드로 시각화하고,  
애널리스트 낙관 편향을 보정한 보수적 전망치를 제공하는 시스템을 구축합니다.

---

## [SYSTEM OVERVIEW]

### 시스템 목표
1. 국내 주요 보험사의 IFRS17 기반 계리 지표를 자동 수집·정제
2. 증권사 애널리스트 리포트에서 전망치를 LLM으로 추출
3. 애널리스트 낙관 편향을 정량적으로 보정하여 보수적 컨센서스 산출
4. 실적 vs 전망을 통합한 대시보드 웹페이지 제공
5. 자연어 질의응답 기능으로 계리 인사이트 제공

### 대상 보험사 (초기 커버리지)
- 생명보험: 삼성생명, 한화생명, 교보생명, 신한라이프, 흥국생명
- 손해보험: 삼성화재, DB손보, 현대해상, KB손보, 메리츠화재

---

## [MODULE 1] 데이터 수집 파이프라인

### 1-1. 공시 실적 데이터 수집

#### 데이터 소스 우선순위
```
1순위: 금융감독원 DART API (https://opendart.fss.or.kr)
2순위: 각사 IR 자료 (분기/반기/연간 보고서 PDF)
3순위: 생명보험협회 / 손해보험협회 월별 공시
4순위: 보험개발원 보험통계포털
```

#### 수집 대상 항목 (항목별 DART 태그 또는 PDF 위치 기반 추출)
```python
TARGET_FIELDS = {
    # CSM 관련
    "csm_balance":          "기말 보험계약마진 잔액 (조원)",
    "csm_new_business":     "신계약 CSM (조원)",
    "csm_amortization":     "CSM 상각액 (조원)",
    "csm_adjustment":       "CSM 조정액 (금리·가정변경 등)",
    "csm_coverage_unit":    "보장단위 기준 상각률 (%)",

    # 손익 관련
    "insurance_revenue":    "보험수익 (억원)",
    "insurance_service_expense": "보험서비스비용 (억원)",
    "insurance_profit":     "보험손익 (억원)",
    "investment_profit":    "투자손익 (억원)",
    "net_income":           "당기순이익 (억원)",

    # K-ICS 관련
    "kics_ratio":           "K-ICS 비율 (%)",
    "available_capital":    "가용자본 (억원)",
    "required_capital":     "요구자본 (억원)",

    # 신계약 관련
    "new_business_premium": "신계약 보험료 (억원)",
    "new_business_vif":     "신계약 VIF (억원)",
}
```

#### DART API 연동 코드 구조
```python
import requests
import json

DART_API_KEY = "{사용자_API_KEY}"
DART_BASE_URL = "https://opendart.fss.or.kr/api"

def fetch_dart_financial(corp_code: str, year: str, quarter: str) -> dict:
    """
    DART에서 보험사 재무제표 원본 데이터를 가져옵니다.
    quarter: '11000'=연간, '11001'=1Q, '11002'=반기, '11003'=3Q
    """
    url = f"{DART_BASE_URL}/fnlttSinglAcntAll.json"
    params = {
        "crtfc_key": DART_API_KEY,
        "corp_code": corp_code,
        "bsns_year": year,
        "reprt_code": quarter,
        "fs_div": "CFS"  # 연결재무제표
    }
    response = requests.get(url, params=params)
    return response.json()

def parse_insurance_metrics(dart_data: dict) -> dict:
    """
    DART 원본 데이터에서 보험 계리 지표를 추출합니다.
    IFRS17 항목명 매핑을 적용합니다.
    """
    # IFRS17 계정과목 매핑 딕셔너리
    ACCOUNT_MAP = {
        "보험계약마진": "csm_balance",
        "보험수익": "insurance_revenue",
        "보험서비스비용": "insurance_service_expense",
        # ... (항목 확장)
    }
    parsed = {}
    for item in dart_data.get("list", []):
        account_nm = item.get("account_nm", "")
        for key, field in ACCOUNT_MAP.items():
            if key in account_nm:
                parsed[field] = float(item.get("thstrm_amount", 0)) / 1e8  # 억원 단위
    return parsed
```

### 1-2. 애널리스트 리포트 수집

#### 리포트 수집 방법
```
자동 수집 (권장):
  - 네이버 금융 리서치 섹션 크롤링
  - KIND (한국거래소 상장공시시스템) 애널리스트 리포트 섹션
  - 각 증권사 홈페이지 리서치센터 PDF 링크 크롤링

수동 업로드 (보완):
  - 사용자가 PDF를 직접 시스템에 업로드
  - 에프앤가이드/와이즈리포트 유료 API 연동 (선택)
```

#### PDF → 텍스트 변환
```python
import pdfplumber

def extract_report_text(pdf_path: str) -> str:
    """
    애널리스트 리포트 PDF에서 텍스트와 테이블을 추출합니다.
    """
    full_text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            # 본문 텍스트 추출
            text = page.extract_text() or ""
            full_text += text + "\n"

            # 테이블 추출 (수치 데이터가 담긴 표)
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    if row:
                        full_text += " | ".join([str(cell) for cell in row if cell]) + "\n"

    return full_text
```

---

## [MODULE 2] LLM 기반 리포트 파싱

### 2-1. 전망치 추출 프롬프트

아래 프롬프트를 Claude API (claude-sonnet-4 이상 권장)에 전달하세요.

```
[SYSTEM]
당신은 보험업종 전문 금융 데이터 추출 AI입니다.
애널리스트 리포트 텍스트에서 보험 계리 관련 전망 수치를 정확하게 추출합니다.
반드시 JSON 형식으로만 응답하며, 추측값은 절대 생성하지 않습니다.
명확한 근거가 없는 항목은 반드시 null로 표기합니다.

[USER]
아래 애널리스트 리포트에서 다음 항목들을 추출하여 JSON으로 반환하세요.

추출 항목:
{
  "meta": {
    "company_name": "분석 대상 보험사명",
    "broker_name": "증권사명",
    "analyst_name": "애널리스트명",
    "report_date": "발간일 (YYYY-MM-DD)",
    "investment_opinion": "투자의견 (매수/중립/매도)",
    "target_price": "목표주가 (원)",
    "report_title": "리포트 제목"
  },
  "forecasts": {
    "2024E": {
      "csm_balance": "보유 CSM (조원, 소수점 1자리)",
      "csm_new_business": "신계약 CSM (조원)",
      "csm_amortization": "CSM 상각액 (조원)",
      "insurance_profit": "보험손익 (억원)",
      "investment_profit": "투자손익 (억원)",
      "net_income": "당기순이익 (억원)",
      "kics_ratio": "K-ICS 비율 (%)",
      "roe": "ROE (%)"
    },
    "2025E": { /* 동일 구조 */ },
    "2026E": { /* 동일 구조 */ }
  },
  "key_assumptions": {
    "new_business_growth_rate": "신계약 성장률 가정 (%)",
    "interest_rate_assumption": "금리 가정 (%)",
    "csm_amortization_rate": "CSM 상각률 가정 (%)",
    "loss_ratio_assumption": "손해율 가정 (손보사의 경우, %)"
  },
  "risk_factors": ["리스크 요인 1", "리스크 요인 2"],
  "upside_factors": ["상승 요인 1", "상승 요인 2"],
  "optimism_signals": {
    "aggressive_growth_assumption": true or false,
    "favorable_rate_assumption": true or false,
    "insufficient_risk_disclosure": true or false,
    "opinion_unchanged_despite_miss": true or false,
    "optimism_score": "낙관 편향 점수 (1=중립~5=매우낙관적)"
  }
}

수치가 명확히 언급되지 않은 경우 반드시 null로 표기하세요.
단위를 반드시 통일하세요 (조원, 억원, %).

[리포트 본문]
{report_text}
```

### 2-2. 파싱 결과 검증

```python
def validate_parsed_report(parsed: dict) -> dict:
    """
    LLM 파싱 결과의 수치 합리성을 검증합니다.
    이상값은 플래그 처리하고 수동 검수 대기열에 추가합니다.
    """
    warnings = []

    for year, data in parsed.get("forecasts", {}).items():
        csm = data.get("csm_balance")
        ins_profit = data.get("insurance_profit")
        kics = data.get("kics_ratio")

        # K-ICS 비율 범위 검증
        if kics and not (100 <= kics <= 500):
            warnings.append(f"{year} K-ICS 비율 이상값: {kics}%")

        # CSM 규모 검증 (대형사 기준 1~30조 범위)
        if csm and not (0.5 <= csm <= 50):
            warnings.append(f"{year} CSM 이상값: {csm}조")

        # 보험손익 부호 확인
        if ins_profit and ins_profit < -50000:
            warnings.append(f"{year} 보험손익 극단적 음수: {ins_profit}억")

    parsed["validation_warnings"] = warnings
    parsed["requires_manual_review"] = len(warnings) > 0
    return parsed
```

---

## [MODULE 3] 낙관 편향 보정 엔진

### 3-1. 편향 보정 원칙

애널리스트 리포트는 구조적으로 낙관 편향을 가집니다.
- IB 영업 관계로 인한 긍정적 의견 유지 압력
- 신계약 성장률 및 금리 가정의 공격적 설정 경향
- 국내 보험업종 리포트의 매수 의견 비율 90% 이상
- 전망 기간이 길수록 편향 누적 증가

### 3-2. 편향 보정 계수 시스템

```python
# 초기값: 문헌 기반 업계 평균 편향 계수
# 데이터 축적 후 실적-전망 오차 분석으로 자동 갱신

BIAS_CORRECTION_FACTORS = {
    # [항목별 기본 보정계수] (1.0 = 보정 없음, 0.9 = 10% 하향)
    "csm_balance":       0.93,  # CSM 전망: 평균 7% 상향 편향
    "csm_new_business":  0.88,  # 신계약 CSM: 평균 12% 상향 편향 (가장 큼)
    "insurance_profit":  0.91,  # 보험손익: 평균 9% 상향 편향
    "investment_profit": 0.95,  # 투자손익: 금리 가정 편향 5%
    "net_income":        0.90,  # 당기순이익: 평균 10% 상향 편향
    "kics_ratio":        0.97,  # K-ICS: 규제수치로 편향 작음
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
    """
    horizon = forecast_year - base_year + 1
    horizon_discount = HORIZON_DISCOUNT.get(min(horizon, 3), 0.94)
    field_coeff = BIAS_CORRECTION_FACTORS.get(field, 0.92)
    optimism_discount = OPTIMISM_SCORE_DISCOUNT.get(optimism_score, 0.97)

    adjusted_base = raw_value * field_coeff * horizon_discount * optimism_discount

    return {
        "raw": raw_value,
        "base": round(adjusted_base, 2),                    # Base 시나리오 (50%)
        "bull": round(adjusted_base * 1.08, 2),             # Bull 시나리오 (25%)
        "bear": round(adjusted_base * 0.90, 2),             # Bear 시나리오 (25%)
        "total_discount_rate": round(
            (1 - field_coeff * horizon_discount * optimism_discount) * 100, 1
        ),
        "applied_coefficients": {
            "field_bias": field_coeff,
            "horizon_discount": horizon_discount,
            "optimism_discount": optimism_discount
        }
    }
```

### 3-3. 컨센서스 집계

```python
import numpy as np

def build_consensus(reports: list[dict], field: str, year: str) -> dict:
    """
    복수의 리포트에서 보정된 컨센서스를 집계합니다.
    이상치(IQR 기준)는 제외하고 중간값 중심으로 집계합니다.
    """
    raw_values = []
    adjusted_values = []

    for report in reports:
        raw = report["forecasts"].get(year, {}).get(field)
        if raw is None:
            continue

        adj = apply_bias_correction(
            raw_value=raw,
            field=field,
            forecast_year=int(year[:4]),
            base_year=2024,
            optimism_score=report["optimism_signals"]["optimism_score"]
        )
        raw_values.append(raw)
        adjusted_values.append(adj["base"])

    if not adjusted_values:
        return None

    # IQR 기반 이상치 제거
    q1, q3 = np.percentile(adjusted_values, [25, 75])
    iqr = q3 - q1
    filtered = [v for v in adjusted_values if q1 - 1.5*iqr <= v <= q3 + 1.5*iqr]

    return {
        "raw_consensus":      round(np.mean(raw_values), 2),
        "adjusted_consensus": round(np.mean(filtered), 2),
        "adjusted_median":    round(np.median(filtered), 2),
        "bull":               round(np.percentile(filtered, 75) * 1.05, 2),
        "bear":               round(np.percentile(filtered, 25) * 0.95, 2),
        "report_count":       len(filtered),
        "avg_discount_rate":  round((1 - np.mean(filtered)/np.mean(raw_values)) * 100, 1),
    }
```

### 3-4. 편향 계수 자동 업데이트 (실적 공시 후)

```python
def update_bias_factors(
    actual_value: float,
    consensus_raw: float,
    field: str,
    company: str
):
    """
    실제 공시 실적과 전망치를 비교하여 편향 계수를 업데이트합니다.
    지수 이동 평균(EMA) 방식으로 점진적 업데이트합니다.
    """
    ALPHA = 0.3  # 학습률 (최근 데이터 가중치)

    actual_bias = actual_value / consensus_raw  # 실제 편향 계수
    current_factor = BIAS_CORRECTION_FACTORS[field]
    new_factor = ALPHA * actual_bias + (1 - ALPHA) * current_factor

    # DB에 저장 및 로그 기록
    save_bias_update(field, company, current_factor, new_factor, actual_bias)
    BIAS_CORRECTION_FACTORS[field] = round(new_factor, 3)

    return {
        "field": field,
        "company": company,
        "old_factor": current_factor,
        "new_factor": new_factor,
        "this_quarter_bias": actual_bias
    }
```

---

## [MODULE 4] 외부 데이터 교차 검증

```python
CROSS_VALIDATION_SOURCES = {
    "interest_rate": {
        "source": "한국은행 경제통계시스템 (ECOS API)",
        "url": "https://ecos.bok.or.kr/api",
        "usage": "투자손익 가정의 금리 현실성 검증"
    },
    "industry_new_business": {
        "source": "생명/손해보험협회 월별 신계약 통계",
        "usage": "신계약 성장률 가정이 업계 트렌드 대비 얼마나 낙관적인지 측정"
    },
    "kics_industry_avg": {
        "source": "금감원 보험사 경영공시",
        "usage": "K-ICS 비율 가정의 업계 대비 위치 파악"
    },
    "actuarial_assumptions": {
        "source": "보험개발원 경험통계",
        "usage": "CSM 상각률, 해지율, 손해율 가정의 합리성 검증"
    }
}

def validate_against_external(forecast: dict, external_data: dict) -> dict:
    """
    전망 가정을 외부 데이터와 비교하여 낙관도를 추가 점검합니다.
    """
    flags = []

    # 신계약 성장률 vs 업계 평균 비교
    assumed_growth = forecast["key_assumptions"].get("new_business_growth_rate")
    industry_avg = external_data.get("industry_new_business_growth")
    if assumed_growth and industry_avg:
        if assumed_growth > industry_avg * 1.3:
            flags.append(f"신계약 성장률 가정({assumed_growth}%)이 업계 평균({industry_avg}%) 대비 30% 이상 낙관적")

    # 금리 가정 vs 현재 시장 금리 비교
    assumed_rate = forecast["key_assumptions"].get("interest_rate_assumption")
    market_rate = external_data.get("current_10y_bond_rate")
    if assumed_rate and market_rate:
        if assumed_rate > market_rate + 0.5:
            flags.append(f"금리 가정({assumed_rate}%)이 현재 시장금리({market_rate}%) 대비 50bp 이상 높음")

    return {"external_validation_flags": flags, "flag_count": len(flags)}
```

---

## [MODULE 5] 대시보드 웹페이지

### 5-1. 기술 스택

```
Frontend:  React + Recharts (차트) + TailwindCSS
Backend:   FastAPI (Python)
Database:  PostgreSQL
LLM:       Claude API (claude-sonnet-4)
스케줄러:  APScheduler (자동 데이터 수집)
배포:      Docker + Nginx
```

### 5-2. 대시보드 구성 페이지

#### [Page 1] 종합 현황판 (Overview)
```
┌─────────────────────────────────────────────────────┐
│  보험사 계리 대시보드                    [회사 선택 ▼] │
├──────────────┬──────────────┬──────────────┬────────┤
│  보유 CSM    │ 신계약 CSM   │  K-ICS 비율  │ 보험손익│
│  11.2조     │  2.1조      │  187%        │ 7,520억 │
│  ▲ +8.3% YoY│ ▲ +12.1% YoY│ ▼ -5.2%p YoY│▲+15.2% │
├──────────────┴──────────────┴──────────────┴────────┤
│  [CSM 추이 차트 — 실적(실선) + 전망(점선+밴드)]       │
│                                                     │
│         ···●···                                     │
│      ●──●    ···                                    │
│   ●──●          ···                                 │
│ ──────────────────────────────                      │
│  2022  2023  2024  2025E  2026E                     │
│  ← 실적 공시 →   ← 편향보정 전망 →                   │
└─────────────────────────────────────────────────────┘
```

#### [Page 2] 회사별 상세 뷰
- CSM 워터폴 차트 (기초잔액 → 신계약유입 → 상각 → 가정변경 → 기말잔액)
- 보험손익 구성 분해 (보험수익 / 보험서비스비용 / 기타)
- K-ICS 비율 추이 (150% 규제선 표시)
- 투자손익 및 금리 민감도

#### [Page 3] 회사 간 비교
- 주요 지표 순위 테이블 (CSM, K-ICS, 보험손익, ROE)
- 레이더 차트 (다차원 비교)
- 동종 그룹 내 상대적 위치

#### [Page 4] 전망 & 컨센서스
```
┌────────────────────────────────────────────────────┐
│  삼성생명 보험손익 전망 (2025E)                      │
│                                                    │
│  리포트 원본 컨센서스    8,175억  ──────────────●  │
│  편향 보정 Base (권장)   7,520억  ────────────●    │
│  Bull 시나리오 (25%)     8,120억  ──────────────●  │
│  Bear 시나리오 (25%)     6,770억  ──────●          │
│                                                    │
│  ⚠ 평균 편향 보정률: -8.0% 적용                    │
│  📊 반영 리포트: 6개 (KB·NH·미래에셋·한투·신한·삼성) │
│  📅 최신 리포트: 2024-11-15                        │
│                                                    │
│  [편향 보정 근거 상세보기 ▼]                        │
│  ┌──────────────────────────────────────────────┐  │
│  │ 항목별 보정계수  │ 전망기간 할인 │ 낙관도 할인│  │
│  │ -9% (보험손익)  │ -3% (1년 후) │ -1.5% (3점)│  │
│  └──────────────────────────────────────────────┘  │
└────────────────────────────────────────────────────┘
```

#### [Page 5] AI 질의응답
- 자연어로 계리 데이터 질문
- 예: "삼성생명 CSM이 최근 감소한 주요 원인은?"
- 예: "K-ICS 비율이 가장 안정적인 보험사는?"
- 예: "2025년 보험손익 전망이 가장 보수적인 리포트는?"

### 5-3. API 엔드포인트 설계

```python
# FastAPI 라우터 설계

# 실적 데이터
GET  /api/v1/companies                          # 커버리지 보험사 목록
GET  /api/v1/companies/{company_id}/metrics     # 회사별 핵심 지표
GET  /api/v1/companies/{company_id}/csm         # CSM 상세 데이터
GET  /api/v1/companies/{company_id}/kics        # K-ICS 데이터
GET  /api/v1/companies/{company_id}/pnl         # 손익 데이터

# 전망 데이터
GET  /api/v1/companies/{company_id}/forecasts            # 전망 컨센서스
GET  /api/v1/companies/{company_id}/forecasts/scenarios  # 시나리오별 전망
GET  /api/v1/companies/{company_id}/bias-correction      # 편향 보정 상세

# 리포트 관리
POST /api/v1/reports/upload                     # 리포트 PDF 업로드
POST /api/v1/reports/parse                      # LLM 파싱 실행
GET  /api/v1/reports/{report_id}                # 파싱 결과 조회
GET  /api/v1/reports/pending-review             # 수동 검수 대기 목록

# 비교 분석
GET  /api/v1/comparison/ranking                 # 회사 간 순위
GET  /api/v1/comparison/radar                   # 레이더 차트 데이터

# AI 질의
POST /api/v1/chat                               # 자연어 질의응답

# 시스템 관리
POST /api/v1/admin/refresh-data                 # 데이터 강제 갱신
GET  /api/v1/admin/bias-factors                 # 현재 편향 계수 조회
PUT  /api/v1/admin/bias-factors                 # 편향 계수 수동 조정
```

---

## [MODULE 6] AI 질의응답 엔진

```
[SYSTEM PROMPT — 질의응답 모드]

당신은 국내 보험사 계리 전문 분석 AI입니다.
사용자(보험사 계리 담당자)의 질문에 아래 데이터베이스를 기반으로 답변합니다.

규칙:
1. 수치는 반드시 DB에서 조회된 실제 데이터만 사용하세요. 추측하지 마세요.
2. 전망치 언급 시 반드시 "편향 보정 적용 전망치" 임을 명시하세요.
3. 불확실한 내용은 불확실하다고 명시하세요.
4. 계리 전문 용어를 정확히 사용하세요 (CSM, VIF, K-ICS, BEL 등).
5. 답변 마지막에 데이터 출처(공시일, 리포트 발간일)를 명시하세요.

사용 가능한 데이터:
- 실적 데이터: {actual_data_context}
- 전망 컨센서스: {forecast_consensus_context}
- 최신 리포트 요약: {latest_reports_context}
- 업계 비교 지표: {industry_comparison_context}

사용자 질문: {user_question}
```

---

## [MODULE 7] 데이터베이스 스키마

```sql
-- 보험사 마스터
CREATE TABLE companies (
    id              SERIAL PRIMARY KEY,
    company_name    VARCHAR(100) NOT NULL,
    company_code    VARCHAR(20),          -- DART 기업코드
    sector          VARCHAR(20),          -- 'life' or 'nonlife'
    dart_corp_code  VARCHAR(8),
    listed          BOOLEAN DEFAULT TRUE,
    ticker          VARCHAR(10)
);

-- 실적 데이터 (공시 기반)
CREATE TABLE actual_metrics (
    id              SERIAL PRIMARY KEY,
    company_id      INT REFERENCES companies(id),
    period          VARCHAR(10),          -- '2024Q3', '2024A' 등
    period_type     VARCHAR(10),          -- 'annual', 'quarterly'
    csm_balance     DECIMAL(10,2),        -- 조원
    csm_new_biz     DECIMAL(10,2),
    csm_amort       DECIMAL(10,2),
    insurance_profit DECIMAL(12,0),       -- 억원
    investment_profit DECIMAL(12,0),
    net_income      DECIMAL(12,0),
    kics_ratio      DECIMAL(6,2),         -- %
    data_source     VARCHAR(200),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- 애널리스트 리포트 원본
CREATE TABLE analyst_reports (
    id              SERIAL PRIMARY KEY,
    company_id      INT REFERENCES companies(id),
    broker_name     VARCHAR(100),
    analyst_name    VARCHAR(100),
    report_date     DATE,
    report_title    VARCHAR(500),
    investment_opinion VARCHAR(20),
    target_price    INT,
    optimism_score  INT CHECK (optimism_score BETWEEN 1 AND 5),
    pdf_path        VARCHAR(500),
    raw_text        TEXT,
    parsed_data     JSONB,               -- LLM 파싱 결과 전체
    validation_passed BOOLEAN,
    created_at      TIMESTAMP DEFAULT NOW()
);

-- 전망치 (리포트별 항목별)
CREATE TABLE forecasts (
    id              SERIAL PRIMARY KEY,
    report_id       INT REFERENCES analyst_reports(id),
    company_id      INT REFERENCES companies(id),
    forecast_year   INT,
    field_name      VARCHAR(50),
    raw_value       DECIMAL(15,2),
    adjusted_value  DECIMAL(15,2),
    bull_value      DECIMAL(15,2),
    bear_value      DECIMAL(15,2),
    discount_rate   DECIMAL(5,2),
    created_at      TIMESTAMP DEFAULT NOW()
);

-- 컨센서스 (집계)
CREATE TABLE consensus (
    id              SERIAL PRIMARY KEY,
    company_id      INT REFERENCES companies(id),
    forecast_year   INT,
    field_name      VARCHAR(50),
    raw_consensus   DECIMAL(15,2),
    adj_consensus   DECIMAL(15,2),
    adj_median      DECIMAL(15,2),
    bull_consensus  DECIMAL(15,2),
    bear_consensus  DECIMAL(15,2),
    report_count    INT,
    avg_discount    DECIMAL(5,2),
    computed_at     TIMESTAMP DEFAULT NOW()
);

-- 편향 계수 이력
CREATE TABLE bias_factor_history (
    id              SERIAL PRIMARY KEY,
    field_name      VARCHAR(50),
    company_id      INT,                  -- NULL이면 전체 적용
    old_factor      DECIMAL(6,4),
    new_factor      DECIMAL(6,4),
    trigger_quarter VARCHAR(10),          -- 어느 실적 공시가 트리거
    actual_bias     DECIMAL(6,4),
    updated_at      TIMESTAMP DEFAULT NOW()
);
```

---

## [MODULE 8] 자동화 스케줄러

```python
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()

# DART 공시 데이터 자동 수집 (분기 실적 공시 시즌)
scheduler.add_job(
    func=collect_dart_data,
    trigger='cron',
    month='2,5,8,11',    # 분기 공시 월
    day='15-30',
    hour='8',
    id='dart_collection'
)

# 애널리스트 리포트 크롤링 (매일)
scheduler.add_job(
    func=crawl_analyst_reports,
    trigger='cron',
    hour='7',
    minute='0',
    id='report_crawling'
)

# 컨센서스 재계산 (리포트 신규 수집 후)
scheduler.add_job(
    func=recompute_consensus,
    trigger='cron',
    hour='8',
    minute='0',
    id='consensus_update'
)

# 편향 계수 업데이트 (분기 실적 공시 후)
scheduler.add_job(
    func=update_all_bias_factors,
    trigger='cron',
    month='2,5,8,11',
    day='20',
    hour='10',
    id='bias_update'
)

scheduler.start()
```

---

## [구현 단계 로드맵]

### Phase 1 — 데이터 기반 구축 (1~2개월)
- [ ] DART API 연동 및 주요 10개사 실적 데이터 수집
- [ ] PDF 파싱 파이프라인 구축 (pdfplumber + LLM)
- [ ] PostgreSQL 스키마 구축 및 초기 데이터 적재
- [ ] 기본 편향 보정 계수 세팅

### Phase 2 — 대시보드 MVP (1개월)
- [ ] React 대시보드 UI 구축
- [ ] CSM / K-ICS / 손익 차트 구현
- [ ] 실적 vs 보정 전망 시각화
- [ ] FastAPI 백엔드 연동

### Phase 3 — 전망 고도화 (2개월)
- [ ] 복수 리포트 컨센서스 집계 자동화
- [ ] 시나리오 밴드 차트 구현
- [ ] 편향 계수 자동 업데이트 로직
- [ ] 외부 데이터 교차 검증 연동

### Phase 4 — AI 질의응답 (1개월)
- [ ] Claude API 연동 자연어 질의응답
- [ ] 리포트 자동 요약 기능
- [ ] 전망 변화(Revision) 추적 기능

---

## [주요 제약 및 준수 사항]

1. **저작권**: 애널리스트 리포트 원문은 사내 시스템 내에서만 처리하며 외부 공유 금지
2. **데이터 정확성**: LLM 파싱 수치는 원본 공시 데이터와 반드시 교차 검증
3. **편향 보정 투명성**: 보정률과 근거를 사용자에게 항상 명시적으로 표시
4. **수동 검수**: 이상값 플래그된 데이터는 계리 담당자의 수동 검수 후 반영
5. **면책 고지**: 본 시스템의 전망치는 투자 목적이 아닌 내부 계리 분석용임을 명시
6. **보안**: 보험사 내부 재무 데이터는 사내망 내 폐쇄 환경에서만 운용

---

*본 프롬프트 문서 버전: v1.0*  
*작성 기준: IFRS17 / K-ICS 체계 기반*  
*업데이트 필요 시: 금감원 공시 기준 변경, DART API 버전 업그레이드 반영*