import logging
from pathlib import Path
from typing import TYPE_CHECKING
from datetime import datetime

from src.events import (
    EventEmitter,
    EVENT_SESSION_START,
    EVENT_SESSION_END,
    EVENT_SESSION_UPDATE,
    EVENT_BUTTON_PRESS,
)
from src.models import Session, ButtonEvent

if TYPE_CHECKING:
    from src.workspace import Workspace

logger = logging.getLogger(__name__)


class SessionLogger:
    """Per-session logger that writes session-specific logs to session folder."""

    def __init__(self, event_emitter: EventEmitter, workspace: "Workspace"):
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.session_loggers: dict[str, logging.Logger] = {}
        self.session_handlers: dict[str, logging.FileHandler] = {}

        event_emitter.on(EVENT_SESSION_START, self.on_session_start)
        event_emitter.on(EVENT_SESSION_END, self.on_session_end)
        event_emitter.on(EVENT_SESSION_UPDATE, self.on_session_update)
        event_emitter.on(EVENT_BUTTON_PRESS, self.on_button_press)

    def _create_session_logger(self, session_id: str) -> logging.Logger:
        """Create a logger specific to this session."""
        session_path = self.workspace.get_session_path(session_id)
        if not session_path:
            logger.error(f"No session path found for {session_id}")
            return None

        log_file = session_path / "session.log"

        session_logger = logging.getLogger(f"session.{session_id}")
        session_logger.setLevel(logging.DEBUG)
        session_logger.propagate = False

        file_handler = logging.FileHandler(log_file, mode="a")
        file_handler.setLevel(logging.DEBUG)

        formatter = logging.Formatter(
            "%(asctime)s - %(levelname)s - %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
        )
        file_handler.setFormatter(formatter)

        session_logger.addHandler(file_handler)

        self.session_loggers[session_id] = session_logger
        self.session_handlers[session_id] = file_handler

        return session_logger

    def _remove_session_logger(self, session_id: str):
        """Remove and cleanup session logger."""
        if session_id in self.session_handlers:
            handler = self.session_handlers[session_id]
            handler.close()
            del self.session_handlers[session_id]

        if session_id in self.session_loggers:
            session_logger = self.session_loggers[session_id]
            for handler in session_logger.handlers[:]:
                handler.close()
                session_logger.removeHandler(handler)
            del self.session_loggers[session_id]

    def get_session_logger(self, session_id: str) -> logging.Logger:
        """Get the logger for a specific session."""
        return self.session_loggers.get(session_id)

    async def on_session_start(self, session: Session):
        """Handle session start - create session logger."""
        session_logger = self._create_session_logger(session.id)
        if session_logger:
            session_logger.info(
                f"Session started - ID: {session.id}, "
                f"Start time: {session.start_time.isoformat()}"
            )
            session_logger.info(
                f"Initial button event - Button: {session.button_events[-1].button_id}, "
                f"Action: {session.button_events[-1].action}, "
                f"Timestamp: {session.button_events[-1].timestamp.isoformat()}"
            )
            logger.info(f"Session logger created for {session.id}")

    async def on_session_end(self, session: Session):
        """Handle session end - close and remove session logger."""
        session_logger = self.get_session_logger(session.id)
        if session_logger:
            session_logger.info(
                f"Session ended - ID: {session.id}, "
                f"End time: {session.end_time.isoformat()}, "
                f"Duration: {session.duration:.2f}s, "
                f"Total button events: {len(session.button_events)}"
            )
            session_logger.info(f"Session log file closed")

        self._remove_session_logger(session.id)
        logger.info(f"Session logger closed for {session.id}")

    async def on_session_update(self, session: Session):
        """Handle session update - log new button events."""
        session_logger = self.get_session_logger(session.id)
        if session_logger and session.button_events:
            latest_event = session.button_events[-1]
            session_logger.info(
                f"Button event - Button: {latest_event.button_id}, "
                f"Action: {latest_event.action}, "
                f"Timestamp: {latest_event.timestamp.isoformat()}"
            )

    async def on_button_press(self, event: ButtonEvent):
        """Handle button press event."""
        if event.session_id:
            session_logger = self.get_session_logger(event.session_id)
            if session_logger:
                session_logger.info(
                    f"Button press - Button: {event.button_id}, "
                    f"Action: {event.action}, "
                    f"Raw timestamp: {event.timestamp.isoformat()}"
                )

    def log_video_event(self, session_id: str, event_type: str, details: str):
        """Log video recording events."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.info(f"Video recorder - {event_type}: {details}")

    def log_webpage_event(self, session_id: str, event_type: str, details: str):
        """Log webpage recording events."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.info(f"Webpage recorder - {event_type}: {details}")

    def log_opencode_event(self, session_id: str, event_type: str, details: str):
        """Log opencode interaction events."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.info(f"Opencode - {event_type}: {details}")

    def log_error(self, session_id: str, error_type: str, error_msg: str):
        """Log errors during session."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.error(f"{error_type}: {error_msg}")

    def log_warning(self, session_id: str, warning_type: str, warning_msg: str):
        """Log warnings during session."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.warning(f"{warning_type}: {warning_msg}")

    def log_debug(self, session_id: str, debug_type: str, debug_msg: str):
        """Log debug information during session."""
        session_logger = self.get_session_logger(session_id)
        if session_logger:
            session_logger.debug(f"{debug_type}: {debug_msg}")
