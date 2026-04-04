import asyncio
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING

import cv2
import numpy as np
from playwright.async_api import async_playwright, Page, Browser, Playwright

from src.webpage_types import WebpageState, WebpageRecording, WebpageFrame
from src.config import get_config
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.events import EventEmitter
    from src.session_logger import SessionLogger

logger = logging.getLogger(__name__)

EVENT_SESSION_START = "session_start"
EVENT_SESSION_END = "session_end"


class WebpageRecorder:
    """Records webpage screenshots during sessions."""

    def __init__(
        self,
        event_emitter: "EventEmitter | None" = None,
        workspace=None,
        session_logger: "SessionLogger | None" = None,
        auto_subscribe: bool = False,
    ):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.session_logger = session_logger

        self._playwright: Playwright | None = None
        self._browser: Browser | None = None
        self._page: Page | None = None

        self.state = WebpageState.IDLE
        self.current_recording: WebpageRecording | None = None
        self._record_task: asyncio.Task | None = None
        self._frame_number = 0

        if event_emitter and auto_subscribe:
            event_emitter.on(EVENT_SESSION_START, self.on_session_start)
            event_emitter.on(EVENT_SESSION_END, self.on_session_end)

    async def start(self):
        """Initialize Playwright browser."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)
        self._page = await self._browser.new_page(
            viewport={
                "width": self.config.webpage_recorder.viewport_width,
                "height": self.config.webpage_recorder.viewport_height,
            }
        )
        logger.info("Webpage recorder initialized")

    async def stop(self):
        """Stop the recorder and cleanup."""
        if self._record_task:
            self._record_task.cancel()
            try:
                await self._record_task
            except asyncio.CancelledError:
                pass

        if self._page:
            await self._page.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

        logger.info("Webpage recorder stopped")

    async def load_page(self, url: str):
        """Load a webpage for recording."""
        if not self._page:
            raise RuntimeError("Recorder not initialized")

        if not url.startswith(("http://", "https://", "file://")):
            url = f"http://{url}"

        await self._page.goto(url, wait_until="networkidle")
        logger.info(f"Loaded page: {url}")

    async def load_file(self, file_path: Path):
        """Load a local HTML file for recording."""
        if not self._page:
            raise RuntimeError("Recorder not initialized")

        file_url = f"file://{file_path.absolute()}"
        await self._page.goto(file_url, wait_until="networkidle")
        logger.info(f"Loaded file: {file_path}")

    async def on_session_start(self, session):
        """Handle session start - begin recording."""
        session_path = None
        if self.workspace:
            session_path = self.workspace.get_session_path(session.id)
        else:
            session_path = Path("session") / session.id

        webpage_dir = session_path / "webpage"
        webpage_dir.mkdir(parents=True, exist_ok=True)

        self.current_recording = WebpageRecording(
            session_id=session.id,
            start_time=datetime.now(),
            output_dir=webpage_dir,
        )

        self._frame_number = 0
        self.state = WebpageState.RECORDING

        self._record_task = asyncio.create_task(self._record_loop())

        logger.info(f"Started webpage recording: {session.id}")

        if self.session_logger:
            self.session_logger.log_webpage_event(
                session.id, "Recording started", f"Output directory: {webpage_dir}"
            )

    async def on_session_end(self, session):
        """Handle session end - stop recording."""
        self.state = WebpageState.STOPPING

        if self._record_task:
            self._record_task.cancel()
            try:
                await self._record_task
            except asyncio.CancelledError:
                pass

        if self.current_recording:
            self.current_recording.end_time = datetime.now()
            await self._save_timeline()
            logger.info(
                f"Stopped webpage recording: {self.current_recording.frame_count} frames"
            )

            if self.session_logger:
                self.session_logger.log_webpage_event(
                    session.id,
                    "Recording stopped",
                    f"Total frames: {self.current_recording.frame_count}, "
                    f"Output directory: {self.current_recording.output_dir}",
                )

        self.current_recording = None
        self.state = WebpageState.IDLE

    async def _record_loop(self):
        """Main recording loop."""
        try:
            while self.state == WebpageState.RECORDING:
                await self._capture_frame()
                await asyncio.sleep(self.config.webpage_recorder.interval)
        except asyncio.CancelledError:
            await self._capture_frame()
            raise

    def _create_blank_image(self, filepath: Path):
        """Create a blank placeholder image when page is unavailable."""
        width = self.config.webpage_recorder.viewport_width
        height = self.config.webpage_recorder.viewport_height

        blank_image = np.zeros((height, width, 3), dtype=np.uint8)
        blank_image[:] = (42, 42, 42)  # Dark gray background (#2a2a2a)

        if filepath.suffix.lower() == ".png":
            cv2.imwrite(str(filepath), blank_image, [cv2.IMWRITE_PNG_COMPRESSION, 9])
        else:
            cv2.imwrite(str(filepath), blank_image)

        logger.debug(f"Created blank placeholder: {filepath}")

    async def _capture_frame(self):
        """Capture a single screenshot."""
        if not self._page or not self.current_recording:
            return

        timestamp = datetime.now()
        frame_number = self._frame_number
        filename = (
            f"frame_{frame_number:05d}.{self.config.webpage_recorder.output_format}"
        )
        filepath = self.current_recording.output_dir / filename

        try:
            await self._page.reload()
            await asyncio.sleep(10)
            await self._page.screenshot(path=str(filepath))
            logger.debug(f"Captured frame {frame_number}")

            if self.session_logger:
                self.session_logger.log_webpage_event(
                    self.current_recording.session_id,
                    "Frame captured",
                    f"Frame #{frame_number}, File: {filename}",
                )
        except Exception as e:
            logger.warning(f"Failed to capture screenshot, using blank image: {e}")
            self._create_blank_image(filepath)

            if self.session_logger:
                self.session_logger.log_warning(
                    self.current_recording.session_id,
                    "Webpage recorder",
                    f"Failed to capture frame #{frame_number}, used blank placeholder: {str(e)}",
                )

        code_hash = None
        try:
            content = await self._page.content()
            code_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        except Exception as e:
            logger.warning(f"Could not get code hash: {e}")

        frame = WebpageFrame(
            timestamp=timestamp,
            frame_number=frame_number,
            filename=filename,
            code_hash=code_hash,
        )

        self.current_recording.frames.append(frame)
        self._frame_number += 1

    async def _save_timeline(self):
        """Save the timeline JSON."""
        if not self.current_recording:
            return

        timeline_path = self.current_recording.output_dir / "timeline.json"
        self.current_recording.timeline_path = timeline_path

        data = self.current_recording.model_dump(mode="json")
        with open(timeline_path, "w") as f:
            json.dump(data, f, indent=2, default=str)

        logger.info(f"Saved timeline: {timeline_path}")

    async def set_opencode_page(self, session_id: str):
        """Navigate to the opencode-served webpage."""
        url = f"{self.config.opencode.api_url}/preview/{session_id}"
        await self.load_page(url)

    async def capture_single_frame(self, url: str, output_path: Path) -> str:
        """Capture a single screenshot from URL and return the hash."""
        if not self._page:
            raise RuntimeError("Recorder not initialized")

        await self._page.goto(url, wait_until="networkidle")
        await self._page.screenshot(path=str(output_path))

        content = await self._page.content()
        return hashlib.md5(content.encode()).hexdigest()[:8]

    async def capture_from_file(self, file_path: Path, output_path: Path) -> str:
        """Capture screenshot from local HTML file."""
        if not self._page:
            raise RuntimeError("Recorder not initialized")

        file_url = f"file://{file_path.absolute()}"
        await self._page.goto(file_url, wait_until="networkidle")
        await self._page.screenshot(path=str(output_path))

        content = await self._page.content()
        return hashlib.md5(content.encode()).hexdigest()[:8]

    def get_unique_code_hashes(self) -> list[str]:
        """Get list of unique code hashes from current recording."""
        if not self.current_recording:
            return []

        seen = set()
        unique = []
        for frame in self.current_recording.frames:
            if frame.code_hash and frame.code_hash not in seen:
                seen.add(frame.code_hash)
                unique.append(frame.code_hash)
        return unique

    def get_frames_by_hash(self, code_hash: str) -> list[WebpageFrame]:
        """Get all frames with a specific code hash."""
        if not self.current_recording:
            return []

        return [
            frame
            for frame in self.current_recording.frames
            if frame.code_hash == code_hash
        ]

    async def wait_for_page_change(self, timeout: float = 30.0) -> bool:
        """Wait until the page content changes from current hash."""
        if not self._page:
            return False

        try:
            initial_content = await self._page.content()
            initial_hash = hashlib.md5(initial_content.encode()).hexdigest()

            start_time = asyncio.get_event_loop().time()
            while asyncio.get_event_loop().time() - start_time < timeout:
                await asyncio.sleep(0.5)
                content = await self._page.content()
                current_hash = hashlib.md5(content.encode()).hexdigest()
                if current_hash != initial_hash:
                    return True

            return False
        except Exception as e:
            logger.error(f"Error waiting for page change: {e}")
            return False
