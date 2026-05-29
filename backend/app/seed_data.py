"""
초기 데이터 시딩

10개 보험사 마스터 + 샘플 실적 데이터(2022~2025) + 샘플 컨센서스(2026E~2027E)
"""
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.models.company import Company
from app.models.actual_metrics import ActualMetrics
from app.models.consensus import Consensus

COMPANIES = [
    {"company_name": "삼성생명", "company_code": "032830", "sector": "life", "dart_corp_code": "00126380", "ticker": "032830"},
    {"company_name": "한화생명", "company_code": "088350", "sector": "life", "dart_corp_code": "00164742", "ticker": "088350"},
    {"company_name": "교보생명", "company_code": None, "sector": "life", "dart_corp_code": "00120182", "ticker": None, "listed": False},
    {"company_name": "신한라이프", "company_code": None, "sector": "life", "dart_corp_code": "00120030", "ticker": None, "listed": False},
    {"company_name": "흥국생명", "company_code": None, "sector": "life", "dart_corp_code": "00120069", "ticker": None, "listed": False},
    {"company_name": "삼성화재", "company_code": "000810", "sector": "nonlife", "dart_corp_code": "00126187", "ticker": "000810"},
    {"company_name": "DB손보", "company_code": "005830", "sector": "nonlife", "dart_corp_code": "00126299", "ticker": "005830"},
    {"company_name": "현대해상", "company_code": "001450", "sector": "nonlife", "dart_corp_code": "00164779", "ticker": "001450"},
    {"company_name": "KB손보", "company_code": None, "sector": "nonlife", "dart_corp_code": "00120168", "ticker": None, "listed": False},
    {"company_name": "메리츠화재", "company_code": "000060", "sector": "nonlife", "dart_corp_code": "00126031", "ticker": "000060"},
]

# 샘플 실적 데이터 (2022~2025, 대략적인 공시 수치 기반)
SAMPLE_ACTUALS = {
    "삼성생명": [
        {"period": "2022A", "csm_balance": 9.2, "csm_new_biz": 1.8, "csm_amort": 1.2, "insurance_profit": 5800, "investment_profit": 3200, "net_income": 7100, "kics_ratio": 221.3, "roe": 6.8},
        {"period": "2023A", "csm_balance": 10.3, "csm_new_biz": 2.0, "csm_amort": 1.3, "insurance_profit": 6500, "investment_profit": 3500, "net_income": 8200, "kics_ratio": 212.5, "roe": 7.5},
        {"period": "2024A", "csm_balance": 11.2, "csm_new_biz": 2.1, "csm_amort": 1.4, "insurance_profit": 7520, "investment_profit": 3800, "net_income": 9500, "kics_ratio": 198.7, "roe": 8.2},
        {"period": "2025A", "csm_balance": 12.0, "csm_new_biz": 2.3, "csm_amort": 1.5, "insurance_profit": 8100, "investment_profit": 4100, "net_income": 10300, "kics_ratio": 193.2, "roe": 8.7},
    ],
    "한화생명": [
        {"period": "2022A", "csm_balance": 5.8, "csm_new_biz": 1.2, "csm_amort": 0.8, "insurance_profit": 3200, "investment_profit": 1800, "net_income": 3800, "kics_ratio": 178.5, "roe": 5.1},
        {"period": "2023A", "csm_balance": 6.5, "csm_new_biz": 1.4, "csm_amort": 0.9, "insurance_profit": 3800, "investment_profit": 2100, "net_income": 4500, "kics_ratio": 172.3, "roe": 5.8},
        {"period": "2024A", "csm_balance": 7.1, "csm_new_biz": 1.5, "csm_amort": 1.0, "insurance_profit": 4200, "investment_profit": 2300, "net_income": 5100, "kics_ratio": 165.8, "roe": 6.2},
        {"period": "2025A", "csm_balance": 7.6, "csm_new_biz": 1.6, "csm_amort": 1.1, "insurance_profit": 4550, "investment_profit": 2500, "net_income": 5600, "kics_ratio": 161.3, "roe": 6.5},
    ],
    "교보생명": [
        {"period": "2022A", "csm_balance": 6.1, "csm_new_biz": 1.3, "csm_amort": 0.9, "insurance_profit": 3500, "investment_profit": 2000, "net_income": 4200, "kics_ratio": 185.2, "roe": 5.5},
        {"period": "2023A", "csm_balance": 6.8, "csm_new_biz": 1.5, "csm_amort": 1.0, "insurance_profit": 4100, "investment_profit": 2200, "net_income": 4800, "kics_ratio": 179.8, "roe": 6.0},
        {"period": "2024A", "csm_balance": 7.5, "csm_new_biz": 1.6, "csm_amort": 1.1, "insurance_profit": 4600, "investment_profit": 2500, "net_income": 5500, "kics_ratio": 175.3, "roe": 6.5},
        {"period": "2025A", "csm_balance": 8.1, "csm_new_biz": 1.7, "csm_amort": 1.2, "insurance_profit": 5000, "investment_profit": 2700, "net_income": 6100, "kics_ratio": 170.8, "roe": 6.9},
    ],
    "신한라이프": [
        {"period": "2022A", "csm_balance": 3.2, "csm_new_biz": 0.7, "csm_amort": 0.5, "insurance_profit": 1800, "investment_profit": 1100, "net_income": 2200, "kics_ratio": 195.5, "roe": 5.0},
        {"period": "2023A", "csm_balance": 3.6, "csm_new_biz": 0.8, "csm_amort": 0.5, "insurance_profit": 2100, "investment_profit": 1200, "net_income": 2600, "kics_ratio": 190.2, "roe": 5.5},
        {"period": "2024A", "csm_balance": 4.0, "csm_new_biz": 0.9, "csm_amort": 0.6, "insurance_profit": 2400, "investment_profit": 1300, "net_income": 2900, "kics_ratio": 186.7, "roe": 5.9},
        {"period": "2025A", "csm_balance": 4.4, "csm_new_biz": 1.0, "csm_amort": 0.6, "insurance_profit": 2650, "investment_profit": 1400, "net_income": 3200, "kics_ratio": 182.5, "roe": 6.2},
    ],
    "흥국생명": [
        {"period": "2022A", "csm_balance": 1.5, "csm_new_biz": 0.3, "csm_amort": 0.2, "insurance_profit": 850, "investment_profit": 500, "net_income": 1000, "kics_ratio": 165.3, "roe": 3.8},
        {"period": "2023A", "csm_balance": 1.7, "csm_new_biz": 0.4, "csm_amort": 0.2, "insurance_profit": 950, "investment_profit": 550, "net_income": 1150, "kics_ratio": 158.7, "roe": 4.1},
        {"period": "2024A", "csm_balance": 1.9, "csm_new_biz": 0.4, "csm_amort": 0.3, "insurance_profit": 1050, "investment_profit": 600, "net_income": 1280, "kics_ratio": 153.2, "roe": 4.3},
        {"period": "2025A", "csm_balance": 2.1, "csm_new_biz": 0.5, "csm_amort": 0.3, "insurance_profit": 1150, "investment_profit": 650, "net_income": 1400, "kics_ratio": 150.5, "roe": 4.5},
    ],
    "삼성화재": [
        {"period": "2022A", "csm_balance": 7.5, "csm_new_biz": 1.5, "csm_amort": 1.0, "insurance_profit": 8200, "investment_profit": 4100, "net_income": 10500, "kics_ratio": 265.8, "roe": 10.2},
        {"period": "2023A", "csm_balance": 8.3, "csm_new_biz": 1.7, "csm_amort": 1.1, "insurance_profit": 9500, "investment_profit": 4500, "net_income": 12200, "kics_ratio": 258.3, "roe": 11.0},
        {"period": "2024A", "csm_balance": 9.1, "csm_new_biz": 1.8, "csm_amort": 1.2, "insurance_profit": 10800, "investment_profit": 4800, "net_income": 13800, "kics_ratio": 252.1, "roe": 11.8},
        {"period": "2025A", "csm_balance": 9.8, "csm_new_biz": 1.9, "csm_amort": 1.3, "insurance_profit": 11600, "investment_profit": 5100, "net_income": 14900, "kics_ratio": 247.5, "roe": 12.3},
    ],
    "DB손보": [
        {"period": "2022A", "csm_balance": 5.2, "csm_new_biz": 1.1, "csm_amort": 0.7, "insurance_profit": 5800, "investment_profit": 2800, "net_income": 7200, "kics_ratio": 228.5, "roe": 9.5},
        {"period": "2023A", "csm_balance": 5.8, "csm_new_biz": 1.2, "csm_amort": 0.8, "insurance_profit": 6500, "investment_profit": 3100, "net_income": 8100, "kics_ratio": 222.1, "roe": 10.1},
        {"period": "2024A", "csm_balance": 6.3, "csm_new_biz": 1.3, "csm_amort": 0.9, "insurance_profit": 7200, "investment_profit": 3400, "net_income": 9000, "kics_ratio": 218.5, "roe": 10.5},
        {"period": "2025A", "csm_balance": 6.8, "csm_new_biz": 1.4, "csm_amort": 0.9, "insurance_profit": 7800, "investment_profit": 3650, "net_income": 9700, "kics_ratio": 214.2, "roe": 10.9},
    ],
    "현대해상": [
        {"period": "2022A", "csm_balance": 4.8, "csm_new_biz": 1.0, "csm_amort": 0.7, "insurance_profit": 4500, "investment_profit": 2200, "net_income": 5500, "kics_ratio": 195.2, "roe": 8.2},
        {"period": "2023A", "csm_balance": 5.3, "csm_new_biz": 1.1, "csm_amort": 0.7, "insurance_profit": 5200, "investment_profit": 2500, "net_income": 6300, "kics_ratio": 188.7, "roe": 8.8},
        {"period": "2024A", "csm_balance": 5.8, "csm_new_biz": 1.2, "csm_amort": 0.8, "insurance_profit": 5800, "investment_profit": 2700, "net_income": 7100, "kics_ratio": 183.5, "roe": 9.2},
        {"period": "2025A", "csm_balance": 6.2, "csm_new_biz": 1.3, "csm_amort": 0.8, "insurance_profit": 6300, "investment_profit": 2900, "net_income": 7700, "kics_ratio": 179.8, "roe": 9.5},
    ],
    "KB손보": [
        {"period": "2022A", "csm_balance": 3.5, "csm_new_biz": 0.7, "csm_amort": 0.5, "insurance_profit": 3200, "investment_profit": 1500, "net_income": 3800, "kics_ratio": 205.3, "roe": 7.5},
        {"period": "2023A", "csm_balance": 3.9, "csm_new_biz": 0.8, "csm_amort": 0.5, "insurance_profit": 3700, "investment_profit": 1700, "net_income": 4300, "kics_ratio": 198.8, "roe": 8.0},
        {"period": "2024A", "csm_balance": 4.3, "csm_new_biz": 0.9, "csm_amort": 0.6, "insurance_profit": 4100, "investment_profit": 1900, "net_income": 4800, "kics_ratio": 193.5, "roe": 8.3},
        {"period": "2025A", "csm_balance": 4.7, "csm_new_biz": 1.0, "csm_amort": 0.6, "insurance_profit": 4450, "investment_profit": 2050, "net_income": 5200, "kics_ratio": 189.8, "roe": 8.6},
    ],
    "메리츠화재": [
        {"period": "2022A", "csm_balance": 4.5, "csm_new_biz": 1.0, "csm_amort": 0.6, "insurance_profit": 6200, "investment_profit": 3500, "net_income": 8500, "kics_ratio": 235.5, "roe": 14.2},
        {"period": "2023A", "csm_balance": 5.1, "csm_new_biz": 1.2, "csm_amort": 0.7, "insurance_profit": 7500, "investment_profit": 4000, "net_income": 10200, "kics_ratio": 228.3, "roe": 15.5},
        {"period": "2024A", "csm_balance": 5.7, "csm_new_biz": 1.3, "csm_amort": 0.8, "insurance_profit": 8500, "investment_profit": 4300, "net_income": 11500, "kics_ratio": 222.1, "roe": 16.1},
        {"period": "2025A", "csm_balance": 6.2, "csm_new_biz": 1.4, "csm_amort": 0.8, "insurance_profit": 9200, "investment_profit": 4600, "net_income": 12500, "kics_ratio": 217.5, "roe": 16.8},
    ],
}

# 샘플 컨센서스 - 2026E~2027E (보정 적용 후)
SAMPLE_CONSENSUS = {
    "삼성생명": [
        {"year": 2026, "field": "csm_balance", "raw": 13.5, "adj": 12.6, "median": 12.5, "bull": 13.4, "bear": 11.7, "count": 7, "discount": 6.7},
        {"year": 2026, "field": "insurance_profit", "raw": 9100, "adj": 8380, "median": 8350, "bull": 9050, "bear": 7540, "count": 7, "discount": 7.9},
        {"year": 2026, "field": "net_income", "raw": 11800, "adj": 10620, "median": 10580, "bull": 11470, "bear": 9560, "count": 7, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 190.0, "adj": 184.3, "median": 184.0, "bull": 190.5, "bear": 177.5, "count": 7, "discount": 3.0},
        {"year": 2027, "field": "csm_balance", "raw": 14.8, "adj": 13.1, "median": 13.0, "bull": 14.1, "bear": 12.1, "count": 5, "discount": 11.5},
        {"year": 2027, "field": "insurance_profit", "raw": 10200, "adj": 8930, "median": 8880, "bull": 9650, "bear": 8030, "count": 5, "discount": 12.5},
        {"year": 2027, "field": "net_income", "raw": 13500, "adj": 11480, "median": 11430, "bull": 12400, "bear": 10320, "count": 5, "discount": 15.0},
        {"year": 2027, "field": "kics_ratio", "raw": 187.0, "adj": 178.8, "median": 178.5, "bull": 185.0, "bear": 172.5, "count": 5, "discount": 4.4},
    ],
    "삼성화재": [
        {"year": 2026, "field": "csm_balance", "raw": 11.0, "adj": 10.2, "median": 10.1, "bull": 10.9, "bear": 9.5, "count": 8, "discount": 7.3},
        {"year": 2026, "field": "insurance_profit", "raw": 13000, "adj": 11830, "median": 11780, "bull": 12770, "bear": 10650, "count": 8, "discount": 9.0},
        {"year": 2026, "field": "net_income", "raw": 16800, "adj": 15120, "median": 15060, "bull": 16330, "bear": 13610, "count": 8, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 244.0, "adj": 236.7, "median": 236.0, "bull": 244.5, "bear": 228.5, "count": 8, "discount": 3.0},
        {"year": 2027, "field": "csm_balance", "raw": 12.2, "adj": 10.8, "median": 10.7, "bull": 11.6, "bear": 10.0, "count": 6, "discount": 11.5},
        {"year": 2027, "field": "insurance_profit", "raw": 14200, "adj": 12430, "median": 12380, "bull": 13420, "bear": 11190, "count": 6, "discount": 12.5},
    ],
    "한화생명": [
        {"year": 2026, "field": "csm_balance", "raw": 8.5, "adj": 7.9, "median": 7.8, "bull": 8.5, "bear": 7.3, "count": 5, "discount": 7.1},
        {"year": 2026, "field": "insurance_profit", "raw": 5100, "adj": 4640, "median": 4620, "bull": 5010, "bear": 4180, "count": 5, "discount": 9.0},
        {"year": 2026, "field": "net_income", "raw": 6500, "adj": 5850, "median": 5820, "bull": 6320, "bear": 5270, "count": 5, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 158.0, "adj": 153.3, "median": 153.0, "bull": 158.5, "bear": 148.0, "count": 5, "discount": 3.0},
    ],
    "교보생명": [
        {"year": 2026, "field": "csm_balance", "raw": 9.0, "adj": 8.4, "median": 8.3, "bull": 9.0, "bear": 7.8, "count": 4, "discount": 6.7},
        {"year": 2026, "field": "insurance_profit", "raw": 5600, "adj": 5100, "median": 5080, "bull": 5510, "bear": 4590, "count": 4, "discount": 8.9},
        {"year": 2026, "field": "net_income", "raw": 7000, "adj": 6300, "median": 6270, "bull": 6800, "bear": 5670, "count": 4, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 168.0, "adj": 163.0, "median": 162.5, "bull": 168.5, "bear": 157.5, "count": 4, "discount": 3.0},
    ],
    "DB손보": [
        {"year": 2026, "field": "csm_balance", "raw": 7.5, "adj": 7.0, "median": 6.9, "bull": 7.5, "bear": 6.5, "count": 6, "discount": 6.7},
        {"year": 2026, "field": "insurance_profit", "raw": 8700, "adj": 7920, "median": 7900, "bull": 8550, "bear": 7130, "count": 6, "discount": 9.0},
        {"year": 2026, "field": "net_income", "raw": 10800, "adj": 9720, "median": 9680, "bull": 10500, "bear": 8750, "count": 6, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 211.0, "adj": 204.7, "median": 204.5, "bull": 211.5, "bear": 198.0, "count": 6, "discount": 3.0},
    ],
    "메리츠화재": [
        {"year": 2026, "field": "csm_balance", "raw": 7.0, "adj": 6.5, "median": 6.4, "bull": 7.0, "bear": 6.0, "count": 7, "discount": 7.1},
        {"year": 2026, "field": "insurance_profit", "raw": 10300, "adj": 9370, "median": 9340, "bull": 10120, "bear": 8430, "count": 7, "discount": 9.0},
        {"year": 2026, "field": "net_income", "raw": 14000, "adj": 12600, "median": 12550, "bull": 13600, "bear": 11340, "count": 7, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 214.0, "adj": 207.6, "median": 207.0, "bull": 214.5, "bear": 200.5, "count": 7, "discount": 3.0},
    ],
    "현대해상": [
        {"year": 2026, "field": "csm_balance", "raw": 6.9, "adj": 6.4, "median": 6.3, "bull": 6.9, "bear": 5.9, "count": 5, "discount": 7.2},
        {"year": 2026, "field": "insurance_profit", "raw": 7000, "adj": 6370, "median": 6350, "bull": 6880, "bear": 5730, "count": 5, "discount": 9.0},
        {"year": 2026, "field": "net_income", "raw": 8600, "adj": 7740, "median": 7710, "bull": 8360, "bear": 6970, "count": 5, "discount": 10.0},
        {"year": 2026, "field": "kics_ratio", "raw": 177.0, "adj": 171.7, "median": 171.5, "bull": 177.5, "bear": 166.0, "count": 5, "discount": 3.0},
    ],
}


async def seed_database(db: AsyncSession):
    """데이터베이스에 초기 데이터를 시딩합니다."""
    result = await db.execute(select(Company).limit(1))
    if result.scalars().first():
        print("데이터가 이미 존재합니다. 시딩을 건너뜁니다.")
        return

    print("초기 데이터 시딩 시작...")

    company_map = {}
    for c_data in COMPANIES:
        company = Company(**c_data)
        db.add(company)
        await db.flush()
        company_map[c_data["company_name"]] = company.id

    for company_name, actuals in SAMPLE_ACTUALS.items():
        cid = company_map.get(company_name)
        if not cid:
            continue
        for a in actuals:
            metrics = ActualMetrics(
                company_id=cid,
                period=a["period"],
                period_type="annual",
                csm_balance=a.get("csm_balance"),
                csm_new_biz=a.get("csm_new_biz"),
                csm_amort=a.get("csm_amort"),
                insurance_profit=a.get("insurance_profit"),
                investment_profit=a.get("investment_profit"),
                net_income=a.get("net_income"),
                kics_ratio=a.get("kics_ratio"),
                roe=a.get("roe"),
                data_source="시드 데이터 (샘플)"
            )
            db.add(metrics)

    for company_name, consensus_list in SAMPLE_CONSENSUS.items():
        cid = company_map.get(company_name)
        if not cid:
            continue
        for c in consensus_list:
            consensus = Consensus(
                company_id=cid,
                forecast_year=c["year"],
                field_name=c["field"],
                raw_consensus=c["raw"],
                adj_consensus=c["adj"],
                adj_median=c["median"],
                bull_consensus=c["bull"],
                bear_consensus=c["bear"],
                report_count=c["count"],
                avg_discount=c["discount"],
            )
            db.add(consensus)

    await db.commit()
    print(f"시딩 완료: {len(company_map)}개 보험사, 실적(2022~2025)/컨센서스(2026E~2027E) 데이터 적재")
