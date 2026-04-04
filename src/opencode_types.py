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
    timestamp: Optional[datetime] = None


class ToolCall(BaseModel):
    name: str
    status: str
    title: Optional[str] = None
    input_summary: Optional[str] = None


class TokenUsage(BaseModel):
    input: int = 0
    output: int = 0
    reasoning: int = 0


class OpencodeResponse(BaseModel):
    content: str
    session_id: str
    code_changes: Optional[str] = None
    reasoning: Optional[str] = None
    tool_calls: list[ToolCall] = []
    tokens: Optional[TokenUsage] = None
    timestamp: Optional[datetime] = None
    opencode_session_id: Optional[str] = None
