from src.config import get_config
from src.events import (
    EventEmitter,
    EVENT_SESSION_START,
    EVENT_SESSION_END,
    EVENT_SESSION_UPDATE,
)
from src.models import Session, SessionState, ButtonEvent
from src.workspace import Workspace
import asyncio
from datetime import datetime
import logging
from typing import Optional

logger = logging.getLogger(__name__)


class SessionManager:
    def __init__(self, event_emitter: EventEmitter, workspace: Workspace):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.current_session: Optional[Session] = None
        self._timeout_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()

    async def handle_button_event(self, event: ButtonEvent):
        async with self._lock:
            if self.current_session is None:
                await self._start_session(event)
            else:
                await self._continue_session(event)

    async def _start_session(self, event: ButtonEvent):
        session_id = datetime.now().strftime(self.config.session.date_format)
        self.current_session = Session(
            id=session_id,
            start_time=event.timestamp,
            state=SessionState.ACTIVE,
        )
        self.current_session.button_events.append(event)

        self.workspace.create_session_folder(session_id)

        event.session_id = session_id

        await self.event_emitter.emit(EVENT_SESSION_START, self.current_session)

        logger.info(f"Session started: {session_id}")
        self._reset_timeout()

    async def _continue_session(self, event: ButtonEvent):
        if not self.current_session:
            return

        event.session_id = self.current_session.id
        self.current_session.button_events.append(event)
        await self.event_emitter.emit(EVENT_SESSION_UPDATE, self.current_session)
        self._reset_timeout()
        logger.debug(f"Session {self.current_session.id} continued with {event.action}")

    def _reset_timeout(self):
        if self._timeout_task:
            self._timeout_task.cancel()
            try:
                pass
            except asyncio.CancelledError:
                pass
        self._timeout_task = asyncio.create_task(self._timeout())

    async def _timeout(self):
        try:
            await asyncio.sleep(self.config.session.timeout_seconds)
            await self._end_session(reason="timeout")
        except asyncio.CancelledError:
            pass

    async def _end_session(self, reason: str = "manual"):
        if self.current_session is None:
            return

        self.current_session.end_time = datetime.now()
        self.current_session.state = SessionState.ENDING

        await self.workspace.save_session_metadata(self.current_session)

        self.workspace.cleanup_old_sessions()

        session_id = self.current_session.id
        await self.event_emitter.emit(EVENT_SESSION_END, self.current_session)

        logger.info(f"Session ended: {session_id} (reason: {reason})")
        self.current_session = None

    async def end_current_session(self):
        await self._end_session(reason="manual")

    def get_current_session(self) -> Optional[Session]:
        return self.current_session

    def get_session_duration(self) -> float:
        if self.current_session:
            return self.current_session.duration
        return 0.0
