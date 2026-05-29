"""
Pydantic 스키마 - Company
"""
from pydantic import BaseModel
from typing import Optional


class CompanyBase(BaseModel):
    company_name: str
    company_code: Optional[str] = None
    sector: Optional[str] = None
    dart_corp_code: Optional[str] = None
    listed: bool = True
    ticker: Optional[str] = None


class CompanyResponse(CompanyBase):
    id: int

    class Config:
        from_attributes = True


class CompanyWithMetrics(CompanyResponse):
    """종합 현황판용 - 최신 핵심 지표 포함"""
    latest_csm_balance: Optional[float] = None
    latest_csm_new_biz: Optional[float] = None
    latest_kics_ratio: Optional[float] = None
    latest_insurance_profit: Optional[float] = None
    csm_yoy_change: Optional[float] = None
    kics_yoy_change: Optional[float] = None
    insurance_profit_yoy_change: Optional[float] = None
