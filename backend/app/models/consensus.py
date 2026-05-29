"""
컨센서스 모델 (집계)
"""
from sqlalchemy import Column, Integer, String, Numeric, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class Consensus(Base):
    __tablename__ = "consensus"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    forecast_year = Column(Integer)
    field_name = Column(String(50))
    raw_consensus = Column(Numeric(15, 2))
    adj_consensus = Column(Numeric(15, 2))
    adj_median = Column(Numeric(15, 2))
    bull_consensus = Column(Numeric(15, 2))
    bear_consensus = Column(Numeric(15, 2))
    report_count = Column(Integer)
    avg_discount = Column(Numeric(5, 2))
    computed_at = Column(DateTime, server_default=func.now())

    # Relationship
    company = relationship("Company", back_populates="consensus_data")
