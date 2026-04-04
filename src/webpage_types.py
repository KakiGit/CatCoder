from pydantic import BaseModel
from datetime import datetime
from pathlib import Path
from typing import Optional
from enum import Enum


class WebpageState(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    STOPPING = "stopping"


class WebpageFrame(BaseModel):
    timestamp: datetime
    frame_number: int
    filename: str
    code_hash: Optional[str] = None


class WebpageRecording(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    output_dir: Path
    frames: list[WebpageFrame] = []
    timeline_path: Optional[Path] = None

    @property
    def frame_count(self) -> int:
        return len(self.frames)
