"""
Pydantic 스키마 - Chat (AI 질의응답)
"""
from pydantic import BaseModel
from typing import Optional, List


class ChatRequest(BaseModel):
    question: str
    company_id: Optional[int] = None


class ChatResponse(BaseModel):
    answer: str
    sources: List[str] = []
    related_data: Optional[dict] = None
