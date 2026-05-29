"""
DART 사업보고서 → Claude 파싱 파이프라인

1. DART API로 사업보고서 목차 조회
2. "재무제표 주석" (개별) 섹션 다운로드
3. Claude API로 CSM, K-ICS, 보험손익 등 핵심 지표 추출
4. DB에 실적 데이터 업데이트
"""
import re
import httpx
import anthropic
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

DART_API_KEY = os.environ.get("DART_API_KEY", "80b08be4cc395dedcf0de2ff2e27b3883f3cd34e")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")

# 정확한 DART corp_code (OpenDartReader로 확인)
COMPANIES = {
    "삼성생명":   {"corp_code": "00126256", "sector": "life"},
    "한화생명":   {"corp_code": "00113058", "sector": "life"},
    "교보생명":   {"corp_code": "00120182", "sector": "life"},
    "삼성화재":   {"corp_code": "00139214", "sector": "nonlife"},
    "DB손보":    {"corp_code": "00159102", "sector": "nonlife"},
    "현대해상":   {"corp_code": "00164973", "sector": "nonlife"},
    "KB손보":    {"corp_code": "00120216", "sector": "nonlife"},
    "메리츠화재":  {"corp_code": "00117744", "sector": "nonlife"},
}

HEADERS = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"}


def find_annual_reports(corp_code: str, start_year: int, end_year: int) -> list:
    """DART에서 사업보고서 목록 조회"""
    url = "https://opendart.fss.or.kr/api/list.json"
    params = {
        "crtfc_key": DART_API_KEY,
        "corp_code": corp_code,
        "bgn_de": f"{start_year}0101",
        "end_de": f"{end_year}1231",
        "pblntf_ty": "A",
        "page_count": 20,
    }
    r = httpx.get(url, params=params, timeout=30)
    data = r.json()
    if data.get("status") != "000":
        return []

    reports = []
    for item in data.get("list", []):
        nm = item.get("report_nm", "")
        if "사업보고서" in nm:
            # 사업연도 추출 (e.g., "2024.12" -> 2024)
            m = re.search(r'\((\d{4})\.\d{2}\)', nm)
            if m:
                year = int(m.group(1))
                reports.append({
                    "year": year,
                    "rcept_no": item["rcept_no"],
                    "report_nm": nm,
                    "rcept_dt": item["rcept_dt"],
                })
    
    # 연도별로 가장 최신 (기재정정 포함) 선택
    by_year = {}
    for r in reports:
        yr = r["year"]
        if yr not in by_year or r["rcept_dt"] > by_year[yr]["rcept_dt"]:
            by_year[yr] = r
    
    return sorted(by_year.values(), key=lambda x: x["year"])


def get_sub_docs(rcept_no: str) -> list:
    """사업보고서 하위 문서 목록 조회"""
    import OpenDartReader
    dart = OpenDartReader(DART_API_KEY)
    sub = dart.sub_docs(rcept_no)
    result = []
    for _, row in sub.iterrows():
        title = str(row.iloc[0]).strip()
        url = str(row.iloc[1]).strip()
        result.append({"title": title, "url": url})
    return result


def fetch_section_text(url: str) -> str:
    """DART 문서 섹션의 HTML을 가져와 텍스트로 변환"""
    r = httpx.get(url, headers=HEADERS, timeout=60, follow_redirects=True)
    text = re.sub(r'<[^>]+>', ' ', r.text)
    text = re.sub(r'&nbsp;', ' ', text)
    text = re.sub(r'&amp;', '&', text)
    text = re.sub(r'&lt;', '<', text)
    text = re.sub(r'&gt;', '>', text)
    text = re.sub(r'&quot;', '"', text)
    text = re.sub(r'\s+', ' ', text).strip()
    return text


def extract_csm_section(full_text: str, max_chars: int = 15000) -> str:
    """전체 주석 텍스트에서 CSM 관련 섹션만 추출"""
    # "보험계약자산 및 보험계약부채" 또는 "보험계약마진의 변동" 부분 찾기
    keywords = [
        '보험계약자산 및 보험계약부채',
        '보험계약부채의 변동',
        '보험계약마진의 변동',
    ]
    
    best_idx = -1
    for kw in keywords:
        idx = full_text.find(kw)
        if idx >= 0 and (best_idx < 0 or idx < best_idx):
            best_idx = idx

    if best_idx >= 0:
        # 해당 위치부터 충분한 양 추출
        return full_text[max(0, best_idx - 200):best_idx + max_chars]
    
    # 못 찾으면 보험계약마진 + 큰 숫자가 밀집된 구간
    for i in range(0, len(full_text) - 3000, 500):
        chunk = full_text[i:i + 3000]
        if '보험계약마진' in chunk and len(re.findall(r'[\d,]{8,}', chunk)) >= 5:
            return full_text[max(0, i - 200):i + max_chars]
    
    return ""


def parse_with_claude(text: str, company_name: str, year: int) -> dict:
    """Claude API로 CSM/K-ICS 등 핵심 지표 파싱"""
    if not ANTHROPIC_API_KEY:
        print("  ❌ ANTHROPIC_API_KEY가 설정되지 않았습니다")
        return {}

    client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)

    prompt = f"""다음은 {company_name}의 {year}년 사업보고서 재무제표 주석(개별/별도) 중 보험계약 관련 부분입니다.

아래 텍스트에서 다음 항목의 수치를 추출해주세요. 단위는 백만원입니다.
재보험을 제외한 값(발행한 보험계약 기준)을 우선합니다.

추출 항목:
1. csm_balance: 기말 보험계약마진(CSM) 잔액 (단위: 백만원)
2. csm_new_biz: 신계약 CSM 유입액 (당기 최초인식 보험계약마진) (단위: 백만원)  
3. csm_amort: CSM 상각액 (보험수익으로 인식된 보험계약마진) (단위: 백만원, 양수로)
4. insurance_revenue: 보험수익 (단위: 백만원)
5. insurance_expense: 보험서비스비용 (단위: 백만원, 양수로)
6. insurance_profit: 보험손익 = 보험수익 - 보험서비스비용 (단위: 백만원)
7. net_income: 당기순이익 (단위: 백만원)

값을 찾을 수 없으면 null로 표기하세요.
반드시 JSON 형식으로만 응답하세요. 다른 텍스트는 출력하지 마세요.

텍스트:
{text[:12000]}"""

    try:
        response = client.messages.create(
            model="claude-3-5-sonnet-20241022",
            max_tokens=1000,
            messages=[{"role": "user", "content": prompt}]
        )
        content = response.content[0].text.strip()
        # JSON 부분 추출
        json_match = re.search(r'\{[^}]+\}', content, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return json.loads(content)
    except Exception as e:
        print(f"  ❌ Claude 파싱 오류: {e}")
        return {}


def run_pipeline():
    """전체 파이프라인 실행"""
    # .env에서 API 키 로드
    global ANTHROPIC_API_KEY
    env_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if os.path.exists(env_path):
        with open(env_path) as f:
            for line in f:
                line = line.strip()
                if line.startswith('ANTHROPIC_API_KEY='):
                    ANTHROPIC_API_KEY = line.split('=', 1)[1].strip('"').strip("'")

    print("=" * 70)
    print("DART 사업보고서 → Claude 파싱 파이프라인")
    print("=" * 70)

    all_results = {}

    for company_name, info in COMPANIES.items():
        print(f"\n{'='*50}")
        print(f"📊 {company_name} (corp_code: {info['corp_code']})")
        print(f"{'='*50}")

        # 1. 사업보고서 목록 조회
        reports = find_annual_reports(info["corp_code"], 2022, 2025)
        if not reports:
            print(f"  ⚠ 사업보고서를 찾을 수 없습니다")
            continue

        company_data = []
        for rpt in reports:
            year = rpt["year"]
            rcept_no = rpt["rcept_no"]
            print(f"\n  📄 {year}년 사업보고서 ({rpt['report_nm']}, rcept={rcept_no})")

            # 2. 하위 문서 목록에서 "재무제표 주석" (개별) 찾기
            try:
                sub_docs = get_sub_docs(rcept_no)
            except Exception as e:
                print(f"  ⚠ 하위문서 조회 실패: {e}")
                continue

            notes_url = None
            for doc in sub_docs:
                title = doc["title"]
                # "재무제표 주석" (개별) 선택, "연결재무제표 주석" 제외
                if "재무제표 주석" in title and "연결" not in title:
                    notes_url = doc["url"]
                    print(f"  → 재무제표 주석(개별) 발견: {title}")
                    break

            if not notes_url:
                # 대안: 연결재무제표 주석이라도 사용
                for doc in sub_docs:
                    if "재무제표 주석" in doc["title"]:
                        notes_url = doc["url"]
                        print(f"  → 대안 사용: {doc['title']}")
                        break

            if not notes_url:
                print(f"  ⚠ 재무제표 주석을 찾을 수 없습니다")
                continue

            # 3. 주석 텍스트 가져오기
            print(f"  📥 주석 텍스트 다운로드 중...")
            full_text = fetch_section_text(notes_url)
            print(f"  → {len(full_text):,}자 다운로드 완료")

            # 4. CSM 관련 섹션 추출
            csm_text = extract_csm_section(full_text)
            if not csm_text:
                print(f"  ⚠ CSM 관련 섹션을 찾을 수 없습니다")
                continue
            print(f"  → CSM 섹션 {len(csm_text):,}자 추출")

            # 5. Claude로 파싱
            print(f"  🤖 Claude 파싱 중...")
            parsed = parse_with_claude(csm_text, company_name, year)
            if parsed:
                print(f"  ✅ 파싱 완료:")
                for k, v in parsed.items():
                    if v is not None:
                        # 백만원 → 조원/억원 변환 표시
                        if k == "csm_balance":
                            print(f"     {k}: {v:,}백만원 ({v/1e6:.1f}조원)")
                        elif v and isinstance(v, (int, float)):
                            print(f"     {k}: {v:,}백만원 ({v/100:.0f}억원)")
                        else:
                            print(f"     {k}: {v}")
                parsed["period"] = f"{year}A"
                company_data.append(parsed)
            else:
                print(f"  ⚠ 파싱 실패")

            # API rate limit
            import time
            time.sleep(1)

        all_results[company_name] = company_data

    # 결과 저장
    output_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "dart_results.json")
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, ensure_ascii=False, indent=2)
    print(f"\n\n✅ 결과 저장: {output_path}")

    # seed_data.py 업데이트용 출력
    print("\n" + "=" * 70)
    print("SAMPLE_ACTUALS 업데이트 데이터")
    print("=" * 70)
    for company, data_list in all_results.items():
        if data_list:
            print(f'\n    "{company}": [')
            for d in data_list:
                csm = d.get("csm_balance")
                csm_new = d.get("csm_new_biz")
                csm_amort = d.get("csm_amort")
                ip = d.get("insurance_profit")
                inv = d.get("investment_profit")
                ni = d.get("net_income")
                period = d.get("period", "")

                csm_t = round(csm / 1e6, 1) if csm else "None"
                csm_new_t = round(csm_new / 1e6, 1) if csm_new else "None"
                csm_amort_t = round(csm_amort / 1e6, 1) if csm_amort else "None"
                ip_v = round(ip / 100, 0) if ip else "None"
                ni_v = round(ni / 100, 0) if ni else "None"

                print(f'        {{"period": "{period}", "csm_balance": {csm_t}, "csm_new_biz": {csm_new_t}, "csm_amort": {csm_amort_t}, "insurance_profit": {ip_v}, "net_income": {ni_v}}},')
            print("    ],")


if __name__ == "__main__":
    run_pipeline()
