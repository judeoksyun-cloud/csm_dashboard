"""
Module 6: AI 질의응답 엔진
"""
import json
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.config import get_settings
from app.models.company import Company
from app.models.actual_metrics import ActualMetrics
from app.models.consensus import Consensus

CHAT_SYSTEM_PROMPT = """당신은 국내 보험사 계리 전문 분석 AI입니다.
사용자(보험사 계리 담당자)의 질문에 아래 데이터베이스를 기반으로 답변합니다.

규칙:
1. 수치는 반드시 DB에서 조회된 실제 데이터만 사용하세요. 추측하지 마세요.
2. 전망치 언급 시 반드시 "편향 보정 적용 전망치" 임을 명시하세요.
3. 불확실한 내용은 불확실하다고 명시하세요.
4. 계리 전문 용어를 정확히 사용하세요 (CSM, VIF, K-ICS, BEL 등).
5. 답변 마지막에 데이터 출처(공시일, 리포트 발간일)를 명시하세요.
6. 한국어로 답변하세요."""


async def build_context(db: AsyncSession, company_id: Optional[int] = None) -> dict:
    """DB에서 질의응답에 필요한 컨텍스트를 구축합니다."""
    context = {"companies": [], "actuals": [], "consensus": []}

    # 회사 목록
    q = select(Company)
    result = await db.execute(q)
    companies = result.scalars().all()
    context["companies"] = [{"id": c.id, "name": c.company_name, "sector": c.sector} for c in companies]

    # 실적 데이터
    q = select(ActualMetrics)
    if company_id:
        q = q.where(ActualMetrics.company_id == company_id)
    q = q.order_by(ActualMetrics.period.desc()).limit(20)
    result = await db.execute(q)
    actuals = result.scalars().all()
    context["actuals"] = [
        {"company_id": a.company_id, "period": a.period,
         "csm_balance": float(a.csm_balance) if a.csm_balance else None,
         "insurance_profit": float(a.insurance_profit) if a.insurance_profit else None,
         "kics_ratio": float(a.kics_ratio) if a.kics_ratio else None,
         "net_income": float(a.net_income) if a.net_income else None}
        for a in actuals
    ]

    # 컨센서스
    q = select(Consensus)
    if company_id:
        q = q.where(Consensus.company_id == company_id)
    result = await db.execute(q)
    cons = result.scalars().all()
    context["consensus"] = [
        {"company_id": c.company_id, "year": c.forecast_year, "field": c.field_name,
         "raw": float(c.raw_consensus) if c.raw_consensus else None,
         "adjusted": float(c.adj_consensus) if c.adj_consensus else None}
        for c in cons
    ]

    return context


async def chat_with_ai(question: str, db: AsyncSession, company_id: Optional[int] = None) -> dict:
    """자연어 질의응답을 처리합니다."""
    settings = get_settings()

    context = await build_context(db, company_id)

    if not settings.ANTHROPIC_API_KEY:
        return {
            "answer": f"[API 키 미설정] 질문: '{question}'\n\n현재 시스템에 등록된 보험사: {len(context['companies'])}개\n실적 데이터: {len(context['actuals'])}건\n컨센서스: {len(context['consensus'])}건\n\nClaude API 키를 설정하면 AI 답변을 받을 수 있습니다.",
            "sources": ["시스템 데이터"],
            "related_data": context
        }

    try:
        import anthropic
        client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)

        user_content = f"""사용 가능한 데이터:
- 보험사 목록: {json.dumps(context['companies'], ensure_ascii=False)}
- 실적 데이터: {json.dumps(context['actuals'], ensure_ascii=False)}
- 전망 컨센서스: {json.dumps(context['consensus'], ensure_ascii=False)}

사용자 질문: {question}"""

        message = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=2048,
            system=CHAT_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_content}]
        )

        return {
            "answer": message.content[0].text,
            "sources": ["DB 실적 데이터", "편향 보정 컨센서스"],
            "related_data": None
        }
    except Exception as e:
        return {"answer": f"AI 응답 오류: {str(e)}", "sources": [], "related_data": None}
