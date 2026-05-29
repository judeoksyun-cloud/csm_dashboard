"""
애널리스트 리포트 모델
"""
from sqlalchemy import Column, Integer, String, Date, Text, Boolean, DateTime, ForeignKey, JSON, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from app.database import Base


class AnalystReport(Base):
    __tablename__ = "analyst_reports"

    id = Column(Integer, primary_key=True, autoincrement=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    broker_name = Column(String(100))
    analyst_name = Column(String(100))
    report_date = Column(Date)
    report_title = Column(String(500))
    investment_opinion = Column(String(20))
    target_price = Column(Integer)
    optimism_score = Column(Integer)  # 1~5
    pdf_path = Column(String(500))
    raw_text = Column(Text)
    parsed_data = Column(JSON)              # LLM 파싱 결과 전체
    validation_passed = Column(Boolean)
    created_at = Column(DateTime, server_default=func.now())

    __table_args__ = (
        CheckConstraint("optimism_score >= 1 AND optimism_score <= 5", name="ck_optimism_score_range"),
    )

    # Relationships
    company = relationship("Company", back_populates="analyst_reports")
    forecasts = relationship("Forecast", back_populates="report")
