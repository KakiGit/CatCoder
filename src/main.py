from src.config import get_config
from src.events import (
    EventEmitter,
    EVENT_BUTTON_PRESS,
    EVENT_SESSION_START,
    EVENT_SESSION_END,
)
from src.button_handler import ButtonHandler
from src.session_manager import SessionManager
from src.audio_player import AudioPlayer
from src.workspace import Workspace
from src.server import create_app
from src.video_recorder import VideoRecorder
from src.opencode_client import OpencodeClient
from src.prompt_queue import PromptQueue
from src.prompt_builder import PromptBuilder
from src.opencode_types import OpencodeRequest
import asyncio
import uvicorn
import logging
import signal
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


async def main():
    config = get_config()

    event_emitter = EventEmitter()
    workspace = Workspace()
    audio_player = AudioPlayer()
    session_manager = SessionManager(event_emitter, workspace)
    button_handler = ButtonHandler(event_emitter)
    video_recorder = VideoRecorder(event_emitter, workspace)
    prompt_queue = PromptQueue(workspace)
    prompt_builder = PromptBuilder()

    async def on_button_press(event):
        audio_player.play(event.button_id)

    async def handle_button_for_opencode(event):
        if not session_manager.current_session:
            return

        current_code = ""
        previous_prompts = prompt_queue.get_previous_prompts(
            session_manager.current_session.id
        )

        prompt = prompt_builder.build_prompt(event, current_code, previous_prompts)

        request = OpencodeRequest(
            prompt=prompt,
            context={
                "button_id": event.button_id,
                "action": event.action.value,
                "session_id": session_manager.current_session.id,
            },
            session_id=session_manager.current_session.id,
        )

        await prompt_queue.enqueue(request)

    async def on_session_start(session):
        prompt_queue.clear_session_prompts(session.id)

    async def on_session_end(session):
        prompt_queue.clear_session_prompts(session.id)

    event_emitter.on(EVENT_BUTTON_PRESS, session_manager.handle_button_event)
    event_emitter.on(EVENT_BUTTON_PRESS, on_button_press)
    event_emitter.on(EVENT_BUTTON_PRESS, handle_button_for_opencode)
    event_emitter.on(EVENT_SESSION_START, on_session_start)
    event_emitter.on(EVENT_SESSION_END, on_session_end)

    button_handler.connect()
    video_recorder.start()

    app = create_app(workspace, session_manager)

    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=config.server.host,
            port=config.server.port,
            loop="asyncio",
            log_level="info",
        )
    )

    def signal_handler(sig, frame):
        logger.info("Shutdown signal received")
        video_recorder.stop()
        button_handler.disconnect()
        prompt_queue.stop_processing()
        sys.exit(0)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        logger.info(f"Starting server on {config.server.host}:{config.server.port}")
        async with OpencodeClient() as client:
            queue_task = asyncio.create_task(prompt_queue.start_processing(client))

            try:
                await server.serve()
            finally:
                prompt_queue.stop_processing()
                queue_task.cancel()
                try:
                    await queue_task
                except asyncio.CancelledError:
                    pass
    finally:
        video_recorder.stop()
        button_handler.disconnect()
        logger.info("Server stopped")


if __name__ == "__main__":
    asyncio.run(main())
