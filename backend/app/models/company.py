"""
보험사 마스터 모델
"""
from sqlalchemy import Column, Integer, String, Boolean
from sqlalchemy.orm import relationship
from app.database import Base


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_name = Column(String(100), nullable=False)
    company_code = Column(String(20))           # DART 기업코드
    sector = Column(String(20))                 # 'life' or 'nonlife'
    dart_corp_code = Column(String(8))
    listed = Column(Boolean, default=True)
    ticker = Column(String(10))

    # Relationships
    actual_metrics = relationship("ActualMetrics", back_populates="company")
    analyst_reports = relationship("AnalystReport", back_populates="company")
    forecasts = relationship("Forecast", back_populates="company")
    consensus_data = relationship("Consensus", back_populates="company")
