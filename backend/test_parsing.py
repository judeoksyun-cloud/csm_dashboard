import asyncio
from dotenv import load_dotenv
load_dotenv()
from app.services.dart_agent import find_annual_reports, extract_tables_as_markdown, get_exact_metrics_mega_prompt
import json

async def test():
    corp_code = "00126256" # 삼성생명
    reports = await find_annual_reports(corp_code, 2024, 2024)
    if not reports: return
    rcept_no = reports[-1]['rcept_no']
    print(f"Testing rcept_no: {rcept_no} for year {reports[-1]['year']}")
    
    # Redefine mega prompt to print raw response
    from app.config import get_settings
    from anthropic import AsyncAnthropic
    import re
    settings = get_settings()
    client = AsyncAnthropic(api_key=settings.ANTHROPIC_API_KEY)
    csm_md = await extract_tables_as_markdown(rcept_no, "보험계약마진", "CSM")
    pnl_md = await extract_tables_as_markdown(rcept_no, "포괄손익계산서", "손익")
    
    prompt = f'''
    당신은 보험계리사입니다. 다음 DART 사업보고서 표 내용에서 핵심 지표 7가지를 정확히 추출하여 JSON으로만 반환하세요.
    ...
    [제공된 데이터]
    {csm_md[:25000]}
    {pnl_md[:20000]}
    '''
    try:
        response = await client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=1000,
            messages=[{'role': 'user', 'content': prompt}]
        )
        print("Raw response:")
        print(response.content[0].text)
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(test())
