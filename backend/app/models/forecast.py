"""
전망치 모델 (리포트별 항목별)
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Forecast(Base):
    __tablename__ = "forecasts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    report_id = Column(Integer, ForeignKey("analyst_reports.id"), nullable=False)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    forecast_year = Column(Integer)
    field_name = Column(String(50))
    raw_value = Column(Numeric(15, 2))
    adjusted_value = Column(Numeric(15, 2))
    bull_value = Column(Numeric(15, 2))
    bear_value = Column(Numeric(15, 2))
    discount_rate = Column(Numeric(5, 2))
    created_at = Column(DateTime, server_default=func.now())

    # Relationships
    report = relationship("AnalystReport", back_populates="forecasts")
    company = relationship("Company", back_populates="forecasts")
