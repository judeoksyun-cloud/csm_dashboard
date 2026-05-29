"""
실적 데이터 모델 (공시 기반)
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class ActualMetrics(Base):
    __tablename__ = "actual_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    period = Column(String(10))           # '2024Q3', '2024A' 등
    period_type = Column(String(10))      # 'annual', 'quarterly'

    # CSM 관련 (조원 단위로 저장, 소수점 8자리 정밀도)
    csm_balance = Column(Numeric(18, 8))
    csm_new_biz = Column(Numeric(18, 8))
    csm_interest = Column(Numeric(18, 8))   # 이자부리
    csm_amort = Column(Numeric(18, 8))      # CSM 상각
    csm_adjustment = Column(Numeric(18, 8)) # 계리적 가정 변경 등 기타 조정액
    csm_product_breakdown = Column(JSON)    # 상품군별 CSM (사망, 건강, 금융 등)

    # 손익 관련 (억원 단위, 소수점 4자리 정밀도로 반올림 오차 제거)
    insurance_revenue = Column(Numeric(16, 4))
    insurance_service_expense = Column(Numeric(16, 4))
    insurance_profit = Column(Numeric(16, 4))
    investment_profit = Column(Numeric(16, 4))
    net_income = Column(Numeric(16, 4))

    # K-ICS 관련
    kics_ratio = Column(Numeric(6, 2))          # %
    available_capital = Column(Numeric(16, 4))  # 억원
    required_capital = Column(Numeric(16, 4))   # 억원

    # 신계약 관련
    new_business_premium = Column(Numeric(16, 4))  # 억원
    new_business_vif = Column(Numeric(16, 4))      # 억원

    # ROE
    roe = Column(Numeric(6, 2))  # %

    data_source = Column(String(200))
    created_at = Column(DateTime, server_default=func.now())

    # Relationship
    company = relationship("Company", back_populates="actual_metrics")
