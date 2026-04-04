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
from typing import Optional, TYPE_CHECKING

if TYPE_CHECKING:
    from src.prompt_queue import PromptQueue

logger = logging.getLogger(__name__)


class SessionManager:
    def __init__(
        self,
        event_emitter: EventEmitter,
        workspace: Workspace,
        prompt_queue: "PromptQueue | None" = None,
    ):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.prompt_queue = prompt_queue
        self.current_session: Optional[Session] = None
        self._timeout_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
        self._opencode_timeout_multiplier = 4

    def set_prompt_queue(self, prompt_queue: "PromptQueue"):
        self.prompt_queue = prompt_queue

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

        logger.info(
            f"Button event recorded: session={session_id}, button={event.button_id}, action={event.action}, timestamp={event.timestamp.isoformat()}"
        )

        await self.event_emitter.emit(EVENT_SESSION_START, self.current_session)

        logger.info(f"Session started: {session_id}")
        self._reset_timeout()

    async def _continue_session(self, event: ButtonEvent):
        if not self.current_session:
            return

        event.session_id = self.current_session.id
        self.current_session.button_events.append(event)
        logger.info(
            f"Button event recorded: session={self.current_session.id}, button={event.button_id}, action={event.action}, timestamp={event.timestamp.isoformat()}"
        )
        await self.event_emitter.emit(EVENT_SESSION_UPDATE, self.current_session)
        self._reset_timeout()

    def _reset_timeout(self):
        if self._timeout_task:
            self._timeout_task.cancel()
            try:
                pass
            except asyncio.CancelledError:
                pass

        timeout_seconds = self.config.session.timeout_seconds
        if self.prompt_queue and self.current_session:
            if self.prompt_queue.is_processing_session(self.current_session.id):
                timeout_seconds *= self._opencode_timeout_multiplier
                logger.debug(
                    f"Opencode active - extended session timeout to {timeout_seconds}s"
                )

        self._timeout_task = asyncio.create_task(self._timeout(timeout_seconds))

    async def _timeout(self, timeout_seconds: float):
        try:
            await asyncio.sleep(timeout_seconds)

            if self.prompt_queue and self.current_session:
                if self.prompt_queue.is_processing_session(self.current_session.id):
                    logger.info(
                        f"Session {self.current_session.id}: opencode still processing, extending timeout"
                    )
                    self._reset_timeout()
                    return

                if self.prompt_queue.has_pending_requests(self.current_session.id):
                    logger.info(
                        f"Session {self.current_session.id}: waiting for opencode to complete"
                    )
                    await self.prompt_queue.wait_for_session_completion(
                        self.current_session.id,
                        timeout=self.config.session.timeout_seconds * 10,
                    )

            await self._end_session(reason="timeout")
        except asyncio.CancelledError:
            pass

    async def _end_session(self, reason: str = "manual"):
        if self.current_session is None:
            return

        session = self.current_session
        self.current_session = None

        session.end_time = datetime.now()
        session.state = SessionState.ENDING

        await self.workspace.save_session_metadata(session)

        self.workspace.cleanup_old_sessions()

        logger.info(f"Session ended: {session.id} (reason: {reason})")
        await self.event_emitter.emit(EVENT_SESSION_END, session)

    async def end_current_session(self):
        await self._end_session(reason="manual")

    def get_current_session(self) -> Optional[Session]:
        return self.current_session

    def get_session_duration(self) -> float:
        if self.current_session:
            return self.current_session.duration
        return 0.0
