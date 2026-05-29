"""
Module 2: PDF 파싱 + LLM 기반 리포트 분석

1. pdfplumber로 PDF → 텍스트+테이블 변환
2. Claude API로 전망치 추출
3. 파싱 결과 검증
"""
import json
from typing import Optional
from app.config import get_settings


async def extract_report_text(pdf_path: str) -> str:
    """
    애널리스트 리포트 PDF에서 텍스트와 테이블을 추출합니다.

    Args:
        pdf_path: PDF 파일 경로

    Returns:
        추출된 전체 텍스트
    """
    try:
        import pdfplumber
    except ImportError:
        return ""

    full_text = ""
    try:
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
                            full_text += " | ".join(
                                [str(cell) for cell in row if cell]
                            ) + "\n"
    except Exception as e:
        print(f"PDF 파싱 오류: {e}")

    return full_text


# LLM 파싱 시스템 프롬프트
PARSE_SYSTEM_PROMPT = """당신은 보험업종 전문 금융 데이터 추출 AI입니다.
애널리스트 리포트 텍스트에서 보험 계리 관련 전망 수치를 정확하게 추출합니다.
반드시 JSON 형식으로만 응답하며, 추측값은 절대 생성하지 않습니다.
명확한 근거가 없는 항목은 반드시 null로 표기합니다."""

PARSE_USER_PROMPT = """아래 애널리스트 리포트에서 다음 항목들을 추출하여 JSON으로 반환하세요.

추출 항목:
{{
  "meta": {{
    "company_name": "분석 대상 보험사명",
    "broker_name": "증권사명",
    "analyst_name": "애널리스트명",
    "report_date": "발간일 (YYYY-MM-DD)",
    "investment_opinion": "투자의견 (매수/중립/매도)",
    "target_price": "목표주가 (원)",
    "report_title": "리포트 제목"
  }},
  "forecasts": {{
    "2025E": {{
      "csm_balance": "보유 CSM (조원, 소수점 1자리)",
      "csm_new_business": "신계약 CSM (조원)",
      "csm_amortization": "CSM 상각액 (조원)",
      "insurance_profit": "보험손익 (억원)",
      "investment_profit": "투자손익 (억원)",
      "net_income": "당기순이익 (억원)",
      "kics_ratio": "K-ICS 비율 (%)",
      "roe": "ROE (%)"
    }},
    "2026E": {{ /* 동일 구조 */ }},
    "2027E": {{ /* 동일 구조 */ }}
  }},
  "key_assumptions": {{
    "new_business_growth_rate": "신계약 성장률 가정 (%)",
    "interest_rate_assumption": "금리 가정 (%)",
    "csm_amortization_rate": "CSM 상각률 가정 (%)",
    "loss_ratio_assumption": "손해율 가정 (손보사의 경우, %)"
  }},
  "risk_factors": ["리스크 요인 1", "리스크 요인 2"],
  "upside_factors": ["상승 요인 1", "상승 요인 2"],
  "optimism_signals": {{
    "aggressive_growth_assumption": true or false,
    "favorable_rate_assumption": true or false,
    "insufficient_risk_disclosure": true or false,
    "opinion_unchanged_despite_miss": true or false,
    "optimism_score": "낙관 편향 점수 (1=중립~5=매우낙관적)"
  }}
}}

수치가 명확히 언급되지 않은 경우 반드시 null로 표기하세요.
단위를 반드시 통일하세요 (조원, 억원, %).

[리포트 본문]
{report_text}"""


async def parse_report_with_llm(report_text: str) -> Optional[dict]:
    """
    Claude API를 사용하여 리포트 텍스트에서 전망치를 추출합니다.

    Args:
        report_text: PDF에서 추출한 리포트 텍스트

    Returns:
        파싱된 결과 딕셔너리 또는 None
    """
    settings = get_settings()

    if not settings.ANTHROPIC_API_KEY:
        return None

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        message = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=4096,
            system=PARSE_SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": PARSE_USER_PROMPT.format(report_text=report_text)
                }
            ]
        )

        response_text = message.content[0].text

        # JSON 추출 (코드 블록 안에 있을 수 있음)
        if "```json" in response_text:
            response_text = response_text.split("```json")[1].split("```")[0]
        elif "```" in response_text:
            response_text = response_text.split("```")[1].split("```")[0]

        return json.loads(response_text.strip())
    except Exception as e:
        print(f"LLM 파싱 오류: {e}")
        return None


def validate_parsed_report(parsed: dict) -> dict:
    """
    LLM 파싱 결과의 수치 합리성을 검증합니다.
    이상값은 플래그 처리하고 수동 검수 대기열에 추가합니다.

    Args:
        parsed: LLM 파싱 결과 딕셔너리

    Returns:
        검증 결과가 추가된 딕셔너리
    """
    warnings = []

    for year, data in parsed.get("forecasts", {}).items():
        if not isinstance(data, dict):
            continue

        csm = data.get("csm_balance")
        ins_profit = data.get("insurance_profit")
        kics = data.get("kics_ratio")

        # K-ICS 비율 범위 검증
        if kics is not None and not (100 <= kics <= 500):
            warnings.append(f"{year} K-ICS 비율 이상값: {kics}%")

        # CSM 규모 검증 (대형사 기준 1~30조 범위)
        if csm is not None and not (0.5 <= csm <= 50):
            warnings.append(f"{year} CSM 이상값: {csm}조")

        # 보험손익 부호 확인
        if ins_profit is not None and ins_profit < -50000:
            warnings.append(f"{year} 보험손익 극단적 음수: {ins_profit}억")

    parsed["validation_warnings"] = warnings
    parsed["requires_manual_review"] = len(warnings) > 0
    return parsed
