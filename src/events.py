from typing import Callable, Awaitable, Any
from collections import defaultdict
import asyncio
import logging

logger = logging.getLogger(__name__)

EventHandler = Callable[[Any], Awaitable[None]]

EVENT_BUTTON_PRESS = "button_press"
EVENT_SESSION_START = "session_start"
EVENT_SESSION_END = "session_end"
EVENT_SESSION_UPDATE = "session_update"


class EventEmitter:
    def __init__(self):
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)

    def on(self, event_name: str, handler: EventHandler):
        self._handlers[event_name].append(handler)

    def off(self, event_name: str, handler: EventHandler):
        if handler in self._handlers[event_name]:
            self._handlers[event_name].remove(handler)

    async def emit(self, event_name: str, data: Any = None):
        handlers = self._handlers.get(event_name, [])
        if not handlers:
            return

        for handler in handlers:
            try:
                await handler(data)
            except Exception as e:
                logger.error(f"Error in handler for {event_name}: {e}")

    def on_sync(self, event_name: str, handler: Callable[[Any], None]):
        async def async_wrapper(data: Any):
            handler(data)

        self.on(event_name, async_wrapper)
