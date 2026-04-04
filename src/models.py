from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from enum import Enum


class ButtonAction(str, Enum):
    ON = "on"
    OFF = "off"
    BRIGHTNESS_UP = "brightness_move_up"
    BRIGHTNESS_DOWN = "brightness_move_down"


class ButtonEvent(BaseModel):
    timestamp: datetime
    button_id: str
    action: ButtonAction
    session_id: Optional[str] = None


class SessionState(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    ENDING = "ending"


class Session(BaseModel):
    id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    state: SessionState = SessionState.IDLE
    button_events: list[ButtonEvent] = []
    video_path: Optional[str] = None
    webpage_path: Optional[str] = None
    opencode_log: Optional[str] = None

    @property
    def duration(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return (datetime.now() - self.start_time).total_seconds()


class SessionMetadata(BaseModel):
    session: Session
    buttons_pressed: list[str]
    prompts_sent: int
    video_duration: Optional[float] = None
