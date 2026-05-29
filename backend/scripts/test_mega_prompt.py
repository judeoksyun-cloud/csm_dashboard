import os, sys, re, json, asyncio
import anthropic
import OpenDartReader
import pandas as pd
from bs4 import BeautifulSoup
import warnings
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings

settings = get_settings()
client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
dart = OpenDartReader(settings.DART_API_KEY)

def extract_tables_as_markdown(xml_text, keyword1, keyword2=""):
    xml_text = xml_text.replace('<TE ', '<td ').replace('</TE>', '</td>')
    xml_text = xml_text.replace('<te ', '<td ').replace('</te>', '</td>')
    soup = BeautifulSoup(xml_text, 'html.parser')
    tables = soup.find_all('table')
    
    md_text = ""
    for table in tables:
        text = table.get_text()
        if keyword1 in text and (not keyword2 or keyword2 in text):
            try:
                dfs = pd.read_html(str(table))
                for df in dfs:
                    md_text += df.to_markdown() + "\n\n"
            except Exception: pass
    return md_text

async def main():
    xml = dart.document('20260331004244')
    csm_md = extract_tables_as_markdown(xml, "보험계약마진")
    if not csm_md: csm_md = extract_tables_as_markdown(xml, "계약서비스마진")
    
    pnl_md = extract_tables_as_markdown(xml, "포괄손익")
    if not pnl_md: pnl_md = extract_tables_as_markdown(xml, "보험손익", "투자손익")

    prompt = f'''
    당신은 최고 수준의 보험 계리사입니다. 다음은 삼성생명 2025년 결산보고서의 재무제표 표들을 마크다운으로 변환한 것입니다.
    
    [핵심 추출 항목]
    1. csm_balance: '별도 재무제표' 및 '발행한 보험계약' 기준의 기말(당기말) CSM(보험계약마진) 잔액. 상품군별로 쪼개져 있다면 모두 합산(Sum)할 것.
    2. csm_new_biz: 당기에 '최초 인식'된 신계약 CSM 유입액. 상품군별로 쪼개져 있다면 합산(Sum)할 것.
    3. insurance_profit: 손익계산서 상의 당기 '보험손익'.
    4. investment_profit: 손익계산서 상의 당기 '투자손익'.
    
    [중요]
    1. 모든 값의 최종 단위는 반드시 '백만 원(Million KRW)' 기준으로 통일하세요. 표의 단위가 '십억 원'이거나 '억 원'이라면 곱셈하여 '백만 원' 단위 숫자로 변환해야 합니다. (예: 표 단위가 십억 원이고 값이 544라면, 544,000으로 출력)
    2. 절대 반올림하지 말고, 기재된 숫자 그대로의 정밀도를 유지하세요.
    3. 응답은 오직 아래 JSON 형식만 반환하세요.
    
    {{
      "csm_balance": 13217874,
      "csm_new_biz": 314050,
      "insurance_profit": 544000,
      "investment_profit": 291000
    }}
    
    [CSM 관련 표]
    {csm_md[:15000]}
    
    [손익 관련 표]
    {pnl_md[:15000]}
    '''
    
    response = client.messages.create(
        model=settings.ANTHROPIC_MODEL,
        max_tokens=300,
        messages=[{'role': 'user', 'content': prompt}]
    )
    print(response.content[0].text)

asyncio.run(main())
