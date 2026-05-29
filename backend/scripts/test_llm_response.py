import os, sys, asyncio
import anthropic
import OpenDartReader
import pandas as pd
from bs4 import BeautifulSoup

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from app.config import get_settings

settings = get_settings()
client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
dart = OpenDartReader(settings.DART_API_KEY)

xml_text = dart.document('20260331004244')
# <te> 태그를 <td> 태그로 변환하여 Pandas가 인식하도록 처리
xml_text = xml_text.replace('<TE', '<td').replace('</TE>', '</td>').replace('<te', '<td').replace('</te>', '</td>')
soup = BeautifulSoup(xml_text, 'html.parser')
tables = soup.find_all('table')

md_text = ""
for table in tables:
    if '13,217,874' in table.get_text():
        try:
            dfs = pd.read_html(str(table))
            md_text += dfs[0].to_markdown()
            break
        except Exception as e:
            print("Pandas Error:", e)

prompt = f'''
당신은 최고 수준의 보험 계리사입니다. 다음은 삼성생명의 재무제표 주석 중 'CSM(계약서비스마진)' 표를 마크다운으로 변환한 것입니다.

[표 내용]
{md_text[:5000]}

이 표에서 '발행한 보험계약'의 기말 잔액(또는 당기말 잔액)의 총 합계를 계산해서 알려주세요.
JSON 형식이 아니라 자유롭게 설명해도 됩니다.
'''

response = client.messages.create(
    model=settings.ANTHROPIC_MODEL,
    max_tokens=300,
    messages=[{'role': 'user', 'content': prompt}]
)
print("=== Claude's Raw Response ===")
print(response.content[0].text)
