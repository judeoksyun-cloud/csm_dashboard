import os, re, json, asyncio
from typing import Optional
import anthropic
import OpenDartReader
import pandas as pd
from bs4 import BeautifulSoup
import httpx
import logging

from app.config import get_settings
from app.database import async_session
from app.models.actual_metrics import ActualMetrics
from app.models.company import Company
from sqlalchemy import select, update, insert

logger = logging.getLogger(__name__)
settings = get_settings()

sync_state = {
    "is_running": False,
    "total_companies": 11,
    "current_company_idx": 0,
    "company_name": "",
    "period": "",
    "message": ""
}

COMPANIES = {
    "삼성생명": "00126256", "한화생명": "00113058", "교보생명": "00120182",
    "삼성화재": "00139214", "DB손보": "00159102", "현대해상": "00164973",
    "KB손보": "00120216", "메리츠화재": "00117744", "흥국생명": "00120255",
    "농협생명": "00889246", "신한라이프": "00160827"
}

# ──────────────────────────────────────────────────────────────────────────────
# 단위 체계: DB에는 항상 **백만원(Million KRW)** 그대로 저장합니다.
#            API 응답에서 프론트엔드에 맞는 단위(조원, 억원 등)로 변환합니다.
# ──────────────────────────────────────────────────────────────────────────────

async def find_annual_reports(corp_code: str, start_year: int, end_year: int):
    url = "https://opendart.fss.or.kr/api/list.json"
    params = {
        "crtfc_key": settings.DART_API_KEY,
        "corp_code": corp_code,
        "bgn_de": f"{start_year}0101",
        "end_de": f"{end_year+1}1231",
        "pblntf_ty": "A",
        "page_count": 50,
    }
    async with httpx.AsyncClient() as client:
        r = await client.get(url, params=params, timeout=30)
    data = r.json()
    if data.get("status") != "000":
        return []

    reports = []
    for item in data.get("list", []):
        nm = item.get("report_nm", "")
        if "사업보고서" in nm:
            m = re.search(r'\((\d{4})\.\d{2}\)', nm)
            if m:
                reports.append({
                    "year": int(m.group(1)),
                    "rcept_no": item["rcept_no"],
                    "rcept_dt": item["rcept_dt"],
                })

    by_year = {}
    for r in reports:
        yr = r["year"]
        if yr not in by_year or r["rcept_dt"] > by_year[yr]["rcept_dt"]:
            by_year[yr] = r
    return sorted(by_year.values(), key=lambda x: x["year"])


def _normalize_dart_xml(xml_text: str) -> str:
    """DART XML의 비표준 태그를 표준 HTML로 정규화합니다 (1회만 호출)."""
    import re as _re
    # TE/te → td (속성 있는 것과 없는 것 모두)
    xml_text = _re.sub(r'<TE(\s|>)', r'<td\1', xml_text)
    xml_text = _re.sub(r'</TE>', '</td>', xml_text)
    xml_text = _re.sub(r'<te(\s|>)', r'<td\1', xml_text)
    xml_text = _re.sub(r'</te>', '</td>', xml_text)
    # TH/th → th (pandas 헤더 인식)
    xml_text = _re.sub(r'<TH(\s|>)', r'<th\1', xml_text)
    xml_text = _re.sub(r'</TH>', '</th>', xml_text)
    return xml_text


def _parse_soup(xml_text: str) -> BeautifulSoup:
    """정규화된 XML을 BeautifulSoup으로 1회 파싱합니다."""
    normalized = _normalize_dart_xml(xml_text)
    return BeautifulSoup(normalized, 'html.parser')


def _extract_tables_from_soup(soup: BeautifulSoup, *keywords) -> str:
    """이미 파싱된 soup에서 키워드를 포함하는 테이블을 마크다운으로 변환합니다."""
    from io import StringIO
    tables = soup.find_all('table')
    md_text = ""
    for table_idx, table in enumerate(tables):
        text = table.get_text()
        if all(kw in text for kw in keywords):
            try:
                context_texts = []
                prev = table.previous_sibling
                for _ in range(10):
                    if not prev:
                        break
                    if hasattr(prev, 'name') and prev.name in ['p', 'div', 'span', 'h1', 'h2', 'h3', 'h4']:
                        t = prev.get_text(strip=True)
                        if t and len(t) < 100:
                            context_texts.append(t)
                    prev = prev.previous_sibling
                
                title_context = " | ".join(reversed(context_texts))
                if not title_context:
                    title_context = "제목 없음"
                
                dfs = pd.read_html(StringIO(str(table)))
                for df in dfs:
                    md_text += f"\n### [표 {table_idx+1}] 컨텍스트: {title_context}\n"
                    md_text += df.to_markdown() + "\n\n"
            except Exception:
                pass
    return md_text


def extract_tables_as_markdown(xml_text: str, *keywords) -> str:
    """하위 호환용 래퍼. soup을 매번 새로 만듭니다."""
    soup = _parse_soup(xml_text)
    return _extract_tables_from_soup(soup, *keywords)


SYSTEM_PROMPT = "당신은 IFRS 17 전문 보험 계리사입니다. 한국 보험사의 재무제표에서 정확한 수치를 추출하는 전문가입니다. 반드시 JSON 형식으로만 응답하세요."


async def _call_claude_json(client, prompt: str, max_tokens: int = 4096) -> dict:
    try:
        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=max_tokens,
            system=SYSTEM_PROMPT,
            messages=[{'role': 'user', 'content': prompt}]
        )
        raw_text = response.content[0].text
        # JSON 블록 추출
        match = re.search(r'```(?:json)?\s*(\{.*?\})\s*```', raw_text, re.DOTALL)
        if match:
            json_str = match.group(1)
        else:
            json_str = raw_text.strip()
            if not json_str.startswith('{'):
                start = json_str.find('{')
                end = json_str.rfind('}')
                if start != -1 and end != -1:
                    json_str = json_str[start:end+1]
        
        return json.loads(json_str)
    except Exception as e:
        logger.error(f"Claude JSON Parsing Error: {e}\nRaw Output: {raw_text if 'raw_text' in locals() else 'None'}")
        return {}


async def extract_csm_metrics(client, company_name: str, csm_md: str) -> dict:
    prompt = f'''당신은 IFRS 17 전문 보험 계리사입니다.
아래 {company_name}의 CSM 변동표 마크다운 데이터에서 지표들을 추출해 JSON으로 응답하세요.

━━━ [단위 변환 최우선 규칙] ━━━
- 각 표 상단에 명시된 [컨텍스트: ...] 부분을 읽고 **표 단위**를 파악하세요.
- 최종 출력은 모두 **백만원(Million KRW)** 단위로 통일하세요. (억원 표면 ×100, 십억원 표면 ×1000)

━━━ [표 추출 주의사항 (매우 중요)] ━━━
- 대형 보험사는 CSM 변동표가 '무배당', '유배당' 등 부문별로 나뉘어 여러 개의 표로 제시됩니다.
- **가장 우선순위**: "합계" 또는 "전체"를 나타내는 종합 표를 찾아 그 값을 사용하세요.
- **합계 표가 없는 경우**: 각 부문별(무배당+유배당 등) 표의 값을 **모두 합산(Sum)**해야 합니다.
- **반드시** "reasoning" 필드에 어떤 표를 선택했는지, 합산했다면 계산식을 명시하세요.

━━━ [추출 대상] ━━━
① csm_balance (기말잔액 합계)
② csm_new_biz (신계약 합계)
③ csm_interest (이자부리 합계)
④ csm_amort (CSM 상각 합계, 양수)
⑤ csm_adjustment (기타 조정 합계, 음수 가능)

━━━ [응답 형식 - JSON만 반환] ━━━
{{
  "reasoning": "<표 선택 및 합산 과정 설명>",
  "csm_balance": <숫자 또는 null>,
  "csm_new_biz": <숫자 또는 null>,
  "csm_interest": <숫자 또는 null>,
  "csm_amort": <숫자 또는 null>,
  "csm_adjustment": <숫자 또는 null>
}}

━━━ [보고서 데이터] ━━━
{csm_md[:150000]}
'''
    return await _call_claude_json(client, prompt)


async def extract_pnl_metrics(client, company_name: str, pnl_md: str) -> dict:
    prompt = f'''당신은 IFRS 17 전문 보험 계리사입니다.
아래 {company_name}의 손익계산서 데이터에서 지표들을 추출해 JSON으로 응답하세요.

━━━ [단위 변환 최우선 규칙] ━━━
- 각 표 상단에 명시된 [컨텍스트: ...] 부분을 읽고 **표 단위**를 파악하세요.
- 최종 출력은 모두 **백만원(Million KRW)** 단위로 통일하세요. (억원 표면 ×100, 십억원 표면 ×1000)

━━━ [추출 대상] ━━━
① insurance_profit (별도 기준 보험손익)
② investment_profit (별도 기준 투자손익)
③ net_income (별도 기준 당기순이익)

━━━ [응답 형식 - JSON만 반환] ━━━
{{
  "reasoning": "<단위 변환 및 값 추출 과정 설명>",
  "insurance_profit": <숫자 또는 null>,
  "investment_profit": <숫자 또는 null>,
  "net_income": <숫자 또는 null>
}}

━━━ [보고서 데이터] ━━━
{pnl_md[:50000]}
'''
    return await _call_claude_json(client, prompt)


async def extract_kics_metrics(client, company_name: str, kics_md: str) -> dict:
    prompt = f'''당신은 IFRS 17 전문 보험 계리사입니다.
아래 {company_name}의 K-ICS(지급여력비율) 데이터에서 지표들을 추출해 JSON으로 응답하세요.

━━━ [단위 변환 최우선 규칙] ━━━
- 자본 금액은 **백만원(Million KRW)** 단위로 통일. (비율은 % 그대로)

━━━ [추출 대상] ━━━
① kics_ratio (K-ICS 비율, %)
② available_capital (가용자본, 백만원)
③ required_capital (요구자본, 백만원)

━━━ [응답 형식 - JSON만 반환] ━━━
{{
  "reasoning": "<추출 과정 설명>",
  "kics_ratio": <숫자 또는 null>,
  "available_capital": <숫자 또는 null>,
  "required_capital": <숫자 또는 null>
}}

━━━ [보고서 데이터] ━━━
{kics_md[:30000]}
'''
    return await _call_claude_json(client, prompt)


async def get_metrics_multi_stage(company_name: str, report_no: str) -> Optional[dict]:
    """
    DART 보고서에서 IFRS 17 CSM 지표, 손익, K-ICS를 3단계로 분할하여 추출합니다.
    응답값은 모두 백만원(Million KRW) 단위입니다.
    XML은 1회만 파싱하고, soup 객체를 재사용하여 성능을 최적화합니다.
    """
    try:
        dart = await asyncio.to_thread(OpenDartReader, settings.DART_API_KEY)
        xml = await asyncio.to_thread(dart.document, report_no)
    except Exception as e:
        logger.error(f"DART Document Load Error [{company_name}]: {e}")
        return None

    # ── XML 1회 파싱 후 soup 재사용 ────────────────────────────────────────
    soup = await asyncio.to_thread(_parse_soup, xml)

    # ── CSM 변동표 (soup 재사용, 파싱 0회) ─────────────────────────────────
    csm_md = _extract_tables_from_soup(soup, "보험계약마진")
    if not csm_md:
        csm_md = _extract_tables_from_soup(soup, "계약서비스마진")
    if not csm_md:
        csm_md = _extract_tables_from_soup(soup, "보험계약부채", "변동")
    if not csm_md:
        csm_md = _extract_tables_from_soup(soup, "보험계약부채", "잔액")
    if not csm_md:
        csm_md = _extract_tables_from_soup(soup, "계약서비스")

    # ── 손익계산서 ──────────────────────────────────────────────────────────
    pnl_md = _extract_tables_from_soup(soup, "포괄손익계산서")
    if not pnl_md:
        pnl_md = _extract_tables_from_soup(soup, "손익계산서")

    # ── K-ICS ──────────────────────────────────────────────────────────────
    kics_md = _extract_tables_from_soup(soup, "K-ICS")
    if not kics_md:
        kics_md = _extract_tables_from_soup(soup, "지급여력")
    if not kics_md:
        kics_md = _extract_tables_from_soup(soup, "가용자본", "요구자본")

    if not csm_md and not pnl_md:
        logger.warning(f"[{company_name}] 관련 표 없음 (rcept_no={report_no})")
        return None

    logger.info(
        f"[{company_name}] 표 추출 완료: CSM={len(csm_md)}자, PnL={len(pnl_md)}자, KICS={len(kics_md)}자"
    )

    client = anthropic.AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)

    # 3단계 독립 추출 병렬 실행
    tasks = []
    if csm_md: tasks.append(extract_csm_metrics(client, company_name, csm_md))
    else: tasks.append(asyncio.sleep(0, result={}))
    
    if pnl_md: tasks.append(extract_pnl_metrics(client, company_name, pnl_md))
    else: tasks.append(asyncio.sleep(0, result={}))
        
    if kics_md: tasks.append(extract_kics_metrics(client, company_name, kics_md))
    else: tasks.append(asyncio.sleep(0, result={}))

    results = await asyncio.gather(*tasks)
    csm_res = results[0] or {}
    pnl_res = results[1] or {}
    kics_res = results[2] or {}
    
    # reasoning 로깅 (각각 별도 키로 저장되므로 덮어쓰기 없음)
    logger.info(f"[{company_name}] CSM Reasoning: {csm_res.get('reasoning', 'N/A')}")
    logger.info(f"[{company_name}] PnL Reasoning: {pnl_res.get('reasoning', 'N/A')}")
    logger.info(f"[{company_name}] KICS Reasoning: {kics_res.get('reasoning', 'N/A')}")
    
    # reasoning 제거 후 통합 (덮어쓰기 문제 원천 차단)
    csm_res.pop("reasoning", None)
    pnl_res.pop("reasoning", None)
    kics_res.pop("reasoning", None)
    
    final_metrics = {
        **csm_res,
        **pnl_res,
        **kics_res
    }
    
    return final_metrics

async def run_sync_agent(target_company_id: Optional[int] = None):
    """
    모든 보험사 또는 특정 보험사의 최신 3개년 사업보고서 데이터를 수집하고 DB에 저장합니다.
    """
    global sync_state
    if sync_state["is_running"]:
        return
        
    sync_state["is_running"] = True
    sync_state["current_company_idx"] = 0
    
    try:
        async with async_session() as session:
            # 동기화 대상 보험사 필터링
            target_companies = {}
            if target_company_id:
                stmt = select(Company).where(Company.id == target_company_id)
                result = await session.execute(stmt)
                company = result.scalar_one_or_none()
                if company:
                    target_companies = {company.company_name: company.dart_corp_code}
            else:
                target_companies = COMPANIES

            sync_state["total_companies"] = len(target_companies)
            
            for company_name, corp_code in target_companies.items():
                sync_state["current_company_idx"] += 1
                sync_state["company_name"] = company_name
                sync_state["message"] = f"{company_name} 보고서 검색 중..."
                
                # 1. 보고서 목록 조회 (최근 3개년)
                reports = await find_annual_reports(corp_code, 2021, 2024)
                
                for report in reports:
                    year = report["year"]
                    report_no = report["rcept_no"]
                    sync_state["period"] = f"{year}년"
                    sync_state["message"] = f"{company_name} {year}년 데이터 추출 중..."
                    
                    # 2. 신규 다단계 추출 에이전트 실행
                    metrics = await get_metrics_multi_stage(company_name, report_no)
                    
                    if metrics:
                        # 3. DB 저장 또는 업데이트
                        # company_id 조회 (target_company_id가 있더라도 정합성을 위해 재조회)
                        stmt = select(Company.id).where(Company.company_name == company_name)
                        result = await session.execute(stmt)
                        company_id = result.scalar()
                        
                        if company_id:
                            period_str = f"{year}A"
                            # 기존 데이터 체크
                            stmt = select(ActualMetrics).where(
                                ActualMetrics.company_id == company_id,
                                ActualMetrics.period == period_str
                            )
                            result = await session.execute(stmt)
                            existing = result.scalar_one_or_none()
                            
                            if existing:
                                # 업데이트
                                update_stmt = update(ActualMetrics).where(
                                    ActualMetrics.id == existing.id
                                ).values(**metrics)
                                await session.execute(update_stmt)
                            else:
                                # 신규 삽입
                                insert_stmt = insert(ActualMetrics).values(
                                    company_id=company_id,
                                    period=period_str,
                                    period_type='annual',
                                    **metrics
                                )
                                await session.execute(insert_stmt)
                            
                            await session.commit()
                            logger.info(f"[{company_name}] {year}년 데이터 저장 완료")
                            
    except Exception as e:
        logger.error(f"Global Sync Error: {e}")
        sync_state["message"] = f"에러 발생: {str(e)}"
    finally:
        sync_state["is_running"] = False
        sync_state["message"] = "동기화 완료"

