import os, sys, re, json, asyncio
import anthropic
import OpenDartReader
from bs4 import BeautifulSoup
import warnings
warnings.filterwarnings('ignore')

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings

settings = get_settings()
client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
dart = OpenDartReader(settings.DART_API_KEY)

def extract_table_section(xml_text, keyword="보험계약마진"):
    soup = BeautifulSoup(xml_text, 'html.parser')
    tables = soup.find_all('table')
    
    target_tables_text = ""
    for table in tables:
        text = table.get_text()
        if keyword in text and ("기말" in text or "당기" in text):
            # 표 내부의 텍스트만 추출 (노이즈 제거)
            target_tables_text += " ".join(text.split()) + "\n---\n"
            
    return target_tables_text

async def get_exact_csm(company_name, report_no):
    xml = dart.document(report_no)
    table_text = extract_table_section(xml, "보험계약마진")
    
    if not table_text:
        table_text = extract_table_section(xml, "계약서비스마진")
        
    prompt = f'''
    당신은 최고 수준의 보험 계리사입니다. 다음은 {company_name}의 재무제표 주석 중 'CSM(계약서비스마진)' 관련 표 내용만 잘라낸 것입니다.
    
    [핵심 지시사항]
    1. '별도 재무제표(Separate)' 및 '발행한 보험계약(재보험 제외)' 기준의 **기말 잔액(또는 당기말 잔액)**을 찾으세요.
    2. 매우 중요: 표에 총액(합계)이 명시되어 있지 않고 사망, 건강, 저축, 금융 등 **상품군별로만 기재되어 있다면, 반드시 해당 상품군들의 기말 잔액을 모두 합산(Sum)**하여 총규모를 계산하세요.
    3. 숫자는 절대 반올림하지 말고, 1의 자리까지 표에 기재된 그대로 출력하세요. (예: 13217874)
    4. 금액 단위는 '백만 원' 기준입니다.
    
    [응답 포맷 (반드시 JSON만 출력)]
    {{"csm_balance": 13217874}}
    
    [추출 대상 표 내용]
    {table_text[:12000]}
    '''
    
    try:
        response = client.messages.create(
            model=settings.ANTHROPIC_MODEL,
            max_tokens=300,
            messages=[{'role': 'user', 'content': prompt}]
        )
        match = re.search(r'\{.*\}', response.content[0].text, re.DOTALL)
        if match:
            return json.loads(match.group(0).replace("'", '"'))
    except Exception as e:
        print(f'Error: {e}')
    return None

async def main():
    print("--- 삼성생명 하이브리드(표 추출 + AI 합산) 검증 ---")
    res_2025 = await get_exact_csm("삼성생명", "20260331004244")
    print(f"2025A 추출 결과: {res_2025}")
    
    res_2024 = await get_exact_csm("삼성생명", "20250331004004")
    print(f"2024A 추출 결과: {res_2024}")

if __name__ == "__main__":
    asyncio.run(main())
