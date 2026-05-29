"""
보험사 계리 대시보드 & 전망 시스템 — FastAPI 메인
"""
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.database import init_db, close_db, async_session
from app.seed_data import seed_database

from app.routers import companies, forecasts, reports, comparison, chat, admin


@asynccontextmanager
async def lifespan(app: FastAPI):
    """앱 시작/종료 시 실행되는 로직"""
    # Startup
    await init_db()

    # 초기 데이터 시딩
    async with async_session() as session:
        await seed_database(session)

    print("✅ 보험사 계리 대시보드 시스템 시작")
    yield

    # Shutdown
    await close_db()
    print("🛑 시스템 종료")


settings = get_settings()

app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    description="국내 보험사 IFRS17 기반 계리 지표 대시보드 및 전망 시스템",
    lifespan=lifespan,
)

# CORS 설정
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 라우터 등록
app.include_router(companies.router)
app.include_router(forecasts.router)
app.include_router(reports.router)
app.include_router(comparison.router)
app.include_router(chat.router)
app.include_router(admin.router)


@app.get("/")
async def root():
    return {
        "name": settings.APP_TITLE,
        "version": settings.APP_VERSION,
        "status": "running",
        "docs": "/docs",
    }


@app.get("/health")
async def health():
    return {"status": "healthy"}
