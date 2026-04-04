from pydantic import BaseModel
from datetime import datetime
from pathlib import Path
from typing import Optional
from enum import Enum


class VideoState(str, Enum):
    IDLE = "idle"
    BUFFERING = "buffering"
    RECORDING = "recording"
    STOPPING = "stopping"


class VideoFrame(BaseModel):
    timestamp: datetime
    frame_number: int


class RecordingGap(BaseModel):
    start_time: datetime
    end_time: Optional[datetime] = None
    duration: float = 0.0
    reconnect_attempts: int = 0


class VideoRecording(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    output_path: str
    frame_count: int = 0
    duration: float = 0.0
    pre_buffer_seconds: float = 0.0
    recording_gaps: list[RecordingGap] = []
