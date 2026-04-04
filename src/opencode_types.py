from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class OpencodeMessage(BaseModel):
    role: str
    content: str
    timestamp: datetime


class OpencodeSession(BaseModel):
    session_id: str
    opencode_id: str
    created_at: datetime
    messages: list[OpencodeMessage] = []


class OpencodeRequest(BaseModel):
    prompt: str
    context: dict
    session_id: str


class OpencodeResponse(BaseModel):
    content: str
    session_id: str
    code_changes: Optional[str] = None
