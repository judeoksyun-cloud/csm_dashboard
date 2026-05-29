"""
API 라우터 - 리포트 (Reports)
"""
import os
import shutil
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.analyst_report import AnalystReport
from app.services.llm_parser import extract_report_text, parse_report_with_llm, validate_parsed_report
from app.config import get_settings

router = APIRouter(prefix="/api/v1/reports", tags=["reports"])


@router.post("/upload")
async def upload_report(
    company_id: int,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    """리포트 PDF 업로드"""
    settings = get_settings()
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    file_path = os.path.join(settings.UPLOAD_DIR, file.filename)
    with open(file_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    report = AnalystReport(company_id=company_id, pdf_path=file_path)
    db.add(report)
    await db.commit()
    await db.refresh(report)

    return {"id": report.id, "filename": file.filename, "status": "uploaded"}


@router.post("/parse")
async def parse_report(report_id: int, db: AsyncSession = Depends(get_db)):
    """LLM 파싱 실행"""
    result = await db.execute(select(AnalystReport).where(AnalystReport.id == report_id))
    report = result.scalars().first()
    if not report:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다")

    if not report.pdf_path:
        raise HTTPException(status_code=400, detail="PDF 파일이 없습니다")

    # PDF → 텍스트 추출
    text = await extract_report_text(report.pdf_path)
    report.raw_text = text

    # LLM 파싱
    parsed = await parse_report_with_llm(text)
    if parsed:
        parsed = validate_parsed_report(parsed)
        report.parsed_data = parsed
        report.validation_passed = not parsed.get("requires_manual_review", False)

        meta = parsed.get("meta", {})
        report.broker_name = meta.get("broker_name")
        report.analyst_name = meta.get("analyst_name")
        report.report_title = meta.get("report_title")
        report.investment_opinion = meta.get("investment_opinion")
        report.target_price = meta.get("target_price")
        report.optimism_score = parsed.get("optimism_signals", {}).get("optimism_score", 3)

    await db.commit()

    return {
        "report_id": report_id,
        "status": "parsed" if parsed else "parse_failed",
        "validation_passed": report.validation_passed,
        "parsed_data": parsed,
    }


@router.get("/{report_id}")
async def get_report(report_id: int, db: AsyncSession = Depends(get_db)):
    """파싱 결과 조회"""
    result = await db.execute(select(AnalystReport).where(AnalystReport.id == report_id))
    report = result.scalars().first()
    if not report:
        raise HTTPException(status_code=404, detail="리포트를 찾을 수 없습니다")

    return {
        "id": report.id,
        "company_id": report.company_id,
        "broker_name": report.broker_name,
        "analyst_name": report.analyst_name,
        "report_date": str(report.report_date) if report.report_date else None,
        "report_title": report.report_title,
        "investment_opinion": report.investment_opinion,
        "target_price": report.target_price,
        "optimism_score": report.optimism_score,
        "validation_passed": report.validation_passed,
        "parsed_data": report.parsed_data,
    }


@router.get("/pending-review")
async def get_pending_review(db: AsyncSession = Depends(get_db)):
    """수동 검수 대기 목록"""
    result = await db.execute(
        select(AnalystReport)
        .where(AnalystReport.validation_passed == False)
        .order_by(AnalystReport.created_at.desc())
    )
    reports = result.scalars().all()

    return [
        {
            "id": r.id, "company_id": r.company_id,
            "broker_name": r.broker_name, "report_title": r.report_title,
            "optimism_score": r.optimism_score,
            "warnings": r.parsed_data.get("validation_warnings", []) if r.parsed_data else []
        }
        for r in reports
    ]
