import os, sys, re, json, asyncio
import anthropic
import OpenDartReader
import pandas as pd
from bs4 import BeautifulSoup
import httpx
import warnings
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings
from app.database import engine
from app.models.actual_metrics import ActualMetrics
from app.models.company import Company
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

settings = get_settings()
client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
dart = OpenDartReader(settings.DART_API_KEY)

COMPANIES = {
    "삼성생명": "00126256", "한화생명": "00113058", "교보생명": "00120182",
    "삼성화재": "00139214", "DB손보": "00159102", "현대해상": "00164973",
    "KB손보": "00120216", "메리츠화재": "00117744"
}

def find_annual_reports(corp_code: str, start_year: int, end_year: int):
    url = "https://opendart.fss.or.kr/api/list.json"
    params = {
        "crtfc_key": settings.DART_API_KEY,
        "corp_code": corp_code,
        "bgn_de": f"{start_year}0101",
        "end_de": f"{end_year}1231",
        "pblntf_ty": "A",
        "page_count": 20,
    }
    r = httpx.get(url, params=params, timeout=30)
    data = r.json()
    if data.get("status") != "000": return []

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

def extract_tables_as_markdown(xml_text, keyword="보험계약마진"):
    xml_text = xml_text.replace('<TE ', '<td ').replace('</TE>', '</td>')
    xml_text = xml_text.replace('<te ', '<td ').replace('</te>', '</td>')
    soup = BeautifulSoup(xml_text, 'html.parser')
    tables = soup.find_all('table')
    
    md_text = ""
    for table in tables:
        if keyword in table.get_text():
            try:
                dfs = pd.read_html(str(table))
                for df in dfs:
                    md_text += df.to_markdown() + "\n\n"
            except Exception as e:
                pass
    return md_text

async def get_exact_csm(company_name, report_no):
    try:
        xml = dart.document(report_no)
    except Exception as e:
        return None

    md_tables = extract_tables_as_markdown(xml, "보험계약마진")
    if not md_tables:
        md_tables = extract_tables_as_markdown(xml, "계약서비스마진")
        if not md_tables:
            md_tables = extract_tables_as_markdown(xml, "보험계약부채")
            
    if not md_tables:
        return None

    prompt = f'''
    당신은 최고 수준의 보험 계리사입니다. 다음은 {company_name}의 재무제표 주석 중 'CSM(계약서비스마진)' 관련 표를 마크다운으로 변환한 것입니다.
    
    [지시사항]
    1. '별도 재무제표' 및 '발행한 보험계약(재보험 제외)' 기준의 **기말 잔액(당기말)**을 찾으세요.
    2. 표에 총액(합계)이 없고 상품군별(사망, 건강, 저축 등)로 나뉘어 있다면, 이들의 기말 잔액을 **모두 합산(Sum)**하세요.
    3. 숫자는 절대 반올림하지 말고, 1의 자리까지 표에 기재된 그대로 숫자로만 출력하세요. (예: 13217874)
    4. 단위는 '백만 원' 기준입니다.
    
    [응답 포맷 (반드시 JSON만 출력)]
    {{"csm_balance": 13217874}}
    
    [표 내용 (Markdown)]
    {md_tables[:35000]}
    '''
    try:
        response = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=300,
            messages=[{'role': 'user', 'content': prompt}]
        )
        match = re.search(r'\{.*\}', response.content[0].text, re.DOTALL)
        if match:
            return json.loads(match.group(0).replace("'", '"')).get('csm_balance')
    except Exception as e:
        pass
    return None

async def main():
    print("="*60)
    print("🚀 전체 보험사 정답값(초정밀 CSM) 자동 수집 파이프라인 가동")
    print("="*60)
    
    async with AsyncSession(engine) as session:
        for company, corp_code in COMPANIES.items():
            print(f"\n▶ [{company}] 공시 보고서 추적 시작...")
            res = await session.execute(select(Company).where(Company.company_name == company))
            comp_obj = res.scalar_one_or_none()
            if not comp_obj: continue
            
            reports = find_annual_reports(corp_code, 2024, 2025)
            if not reports:
                print("  ❌ 보고서를 찾을 수 없습니다.")
                continue
                
            for rpt in reports:
                year = rpt['year']
                rcept_no = rpt['rcept_no']
                period = f"{year}A"
                print(f"  📥 {period} 사업보고서 파싱 중... (문서번호: {rcept_no})")
                
                val_million = await get_exact_csm(company, rcept_no)
                if val_million:
                    val_trillion = val_million / 1e6
                    print(f"  ✅ [SUCCESS] {period} 정밀 공시값 추출: {val_million:,} 백만 원")
                    print(f"     -> DB 동기화: {val_trillion} 조원 업데이트")
                    
                    await session.execute(update(ActualMetrics).where(
                        ActualMetrics.company_id == comp_obj.id,
                        ActualMetrics.period == period
                    ).values(csm_balance=val_trillion))
                else:
                    print(f"  ❌ [FAIL] {period} 파싱 실패 (표 미존재 또는 로직 오류)")
                    
            await session.commit()
    print("\n✅ 전체 파이프라인 실행 및 DB 업데이트 완료!")

if __name__ == "__main__":
    asyncio.run(main())
