import OpenDartReader
from bs4 import BeautifulSoup

dart = OpenDartReader('80b08be4cc395dedcf0de2ff2e27b3883f3cd34e')
xml = dart.document('20260331004244')
soup = BeautifulSoup(xml, 'html.parser')
tables = soup.find_all('table')

for table in tables:
    text = table.get_text()
    if '13,217,874' in text:
        print("FOUND EXACT TABLE!")
        print(table.prettify()[:1500])
        break
