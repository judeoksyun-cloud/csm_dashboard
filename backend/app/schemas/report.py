"""
Pydantic 스키마 - Report & Forecast
"""
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from datetime import date, datetime


class ReportUploadResponse(BaseModel):
    id: int
    filename: str
    status: str


class ReportParseRequest(BaseModel):
    report_id: int


class ReportMeta(BaseModel):
    company_name: Optional[str] = None
    broker_name: Optional[str] = None
    analyst_name: Optional[str] = None
    report_date: Optional[str] = None
    investment_opinion: Optional[str] = None
    target_price: Optional[int] = None
    report_title: Optional[str] = None


class ReportResponse(BaseModel):
    id: int
    company_id: int
    broker_name: Optional[str] = None
    analyst_name: Optional[str] = None
    report_date: Optional[date] = None
    report_title: Optional[str] = None
    investment_opinion: Optional[str] = None
    target_price: Optional[int] = None
    optimism_score: Optional[int] = None
    validation_passed: Optional[bool] = None
    parsed_data: Optional[Dict[str, Any]] = None

    class Config:
        from_attributes = True


class ForecastResponse(BaseModel):
    id: int
    company_id: int
    forecast_year: int
    field_name: str
    raw_value: Optional[float] = None
    adjusted_value: Optional[float] = None
    bull_value: Optional[float] = None
    bear_value: Optional[float] = None
    discount_rate: Optional[float] = None

    class Config:
        from_attributes = True


class ConsensusResponse(BaseModel):
    company_id: int
    forecast_year: int
    field_name: str
    raw_consensus: Optional[float] = None
    adj_consensus: Optional[float] = None
    adj_median: Optional[float] = None
    bull_consensus: Optional[float] = None
    bear_consensus: Optional[float] = None
    report_count: Optional[int] = None
    avg_discount: Optional[float] = None

    class Config:
        from_attributes = True


class BiasDetail(BaseModel):
    """편향 보정 상세 정보"""
    field_name: str
    field_bias: float
    horizon_discount: float
    optimism_discount: float
    total_discount_rate: float


class ScenarioForecast(BaseModel):
    """시나리오별 전망"""
    year: int
    field_name: str
    raw: Optional[float] = None
    base: Optional[float] = None
    bull: Optional[float] = None
    bear: Optional[float] = None
    report_count: int = 0
    avg_discount_rate: Optional[float] = None
