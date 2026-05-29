"""
편향 계수 이력 모델
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime
from sqlalchemy.sql import func
from app.database import Base


class BiasFactorHistory(Base):
    __tablename__ = "bias_factor_history"

    id = Column(Integer, primary_key=True, autoincrement=True)
    field_name = Column(String(50))
    company_id = Column(Integer, nullable=True)  # NULL이면 전체 적용
    old_factor = Column(Numeric(6, 4))
    new_factor = Column(Numeric(6, 4))
    trigger_quarter = Column(String(10))          # 어느 실적 공시가 트리거
    actual_bias = Column(Numeric(6, 4))
    updated_at = Column(DateTime, server_default=func.now())
