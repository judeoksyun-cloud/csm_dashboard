"""
API 라우터 - AI 질의응답 (Chat)
"""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.schemas.chat import ChatRequest, ChatResponse
from app.services.chat_engine import chat_with_ai

router = APIRouter(prefix="/api/v1", tags=["chat"])


@router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    """자연어 질의응답"""
    result = await chat_with_ai(
        question=request.question,
        db=db,
        company_id=request.company_id,
    )
    return ChatResponse(**result)
