"""
Pydantic 스키마 - Metrics (실적 데이터)
"""
from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class MetricsBase(BaseModel):
    period: str
    period_type: str
    csm_balance: Optional[float] = None
    csm_new_biz: Optional[float] = None
    csm_amort: Optional[float] = None
    csm_adjustment: Optional[float] = None
    insurance_revenue: Optional[float] = None
    insurance_service_expense: Optional[float] = None
    insurance_profit: Optional[float] = None
    investment_profit: Optional[float] = None
    net_income: Optional[float] = None
    kics_ratio: Optional[float] = None
    available_capital: Optional[float] = None
    required_capital: Optional[float] = None
    new_business_premium: Optional[float] = None
    new_business_vif: Optional[float] = None
    roe: Optional[float] = None


class MetricsResponse(MetricsBase):
    id: int
    company_id: int

    class Config:
        from_attributes = True


class CSMDetail(BaseModel):
    """CSM 워터폴 차트용"""
    period: str
    opening_balance: Optional[float] = None
    new_business: Optional[float] = None
    amortization: Optional[float] = None
    adjustment: Optional[float] = None
    closing_balance: Optional[float] = None


class CSMTimeSeries(BaseModel):
    """CSM 추이 차트용 (실적 + 전망)"""
    period: str
    actual: Optional[float] = None
    forecast_base: Optional[float] = None
    forecast_bull: Optional[float] = None
    forecast_bear: Optional[float] = None
    is_forecast: bool = False


class KICSData(BaseModel):
    period: str
    kics_ratio: Optional[float] = None
    available_capital: Optional[float] = None
    required_capital: Optional[float] = None
    regulatory_minimum: float = 150.0  # 규제 최저선


class PnLData(BaseModel):
    period: str
    insurance_revenue: Optional[float] = None
    insurance_service_expense: Optional[float] = None
    insurance_profit: Optional[float] = None
    investment_profit: Optional[float] = None
    net_income: Optional[float] = None
