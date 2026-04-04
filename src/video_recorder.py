import cv2
import threading
import asyncio
import time
import json
import aiohttp
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional
import logging
import numpy as np

from src.video_buffer import VideoBuffer
from src.video_types import VideoState, VideoRecording, RecordingGap
from src.events import EventEmitter, EVENT_SESSION_START, EVENT_SESSION_END
from src.config import get_config
from src.workspace import Workspace
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.session_logger import SessionLogger

logger = logging.getLogger(__name__)


def transcode_to_h264(input_path: Path) -> bool:
    """Transcode video to H.264 for better browser compatibility."""
    if not input_path.exists():
        return False

    output_path = input_path.with_suffix(".h264.mp4")

    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(input_path),
                "-c:v",
                "libx264",
                "-preset",
                "fast",
                "-crf",
                "23",
                "-c:a",
                "aac",
                str(output_path),
            ],
            capture_output=True,
            timeout=300,
        )

        if result.returncode == 0 and output_path.exists():
            backup_path = input_path.with_suffix(".original.mp4")
            input_path.rename(backup_path)
            output_path.rename(input_path)
            logger.info(f"Transcoded video to H.264: {input_path}")
            return True
        else:
            logger.error(f"Failed to transcode video: {result.stderr.decode()}")
            if output_path.exists():
                output_path.unlink()
            return False
    except Exception as e:
        logger.error(f"Error transcoding video: {e}")
        return False


class MJPEGStreamParser:
    def __init__(self, stream_url: str, timeout: float = 10.0):
        self.stream_url = stream_url
        self.timeout = timeout
        self._session: Optional[aiohttp.ClientSession] = None
        self._response: Optional[aiohttp.ClientResponse] = None
        self._boundary: str = "--frame"
        self._max_buffer_size = 5 * 1024 * 1024

    async def connect(self):
        timeout = aiohttp.ClientTimeout(total=60.0, connect=30.0, sock_read=30.0)
        self._session = aiohttp.ClientSession(timeout=timeout)
        self._response = await self._session.get(self.stream_url)
        if self._response.status != 200:
            raise RuntimeError(f"Stream unavailable: {self._response.status}")

        content_type = self._response.headers.get("Content-Type", "")
        if "multipart" in content_type:
            boundary = content_type.split("boundary=")[-1].strip()
            if boundary:
                self._boundary = "--" + boundary

    async def read_frame(self, max_timeout_retries: int = 3) -> Optional[np.ndarray]:
        if not self._response:
            return None

        buffer = b""
        boundary_bytes = self._boundary.encode()
        chunk_count = 0
        timeout_retries = 0

        while True:
            try:
                chunk = await asyncio.wait_for(
                    self._response.content.read(512), timeout=3.0
                )
                timeout_retries = 0
            except asyncio.TimeoutError:
                timeout_retries += 1
                if timeout_retries < max_timeout_retries:
                    logger.debug(
                        f"Chunk read timeout, retrying ({timeout_retries}/{max_timeout_retries})"
                    )
                    continue
                logger.warning(
                    f"Frame read timeout after {max_timeout_retries} retries"
                )
                return None

            chunk_count += 1
            if not chunk:
                logger.warning("Stream ended, no more chunks")
                return None
            buffer += chunk

            if len(buffer) > self._max_buffer_size:
                logger.warning(f"Buffer overflow ({len(buffer)} bytes), resetting")
                return None

            if chunk_count % 50 == 0:
                logger.debug(f"Read {chunk_count} chunks, buffer size: {len(buffer)}")

            boundary_start = buffer.find(boundary_bytes)
            if boundary_start >= 0:
                next_boundary = buffer.find(
                    boundary_bytes, boundary_start + len(self._boundary)
                )
                if next_boundary >= 0:
                    frame_data = buffer[boundary_start:next_boundary]

                    header_end = frame_data.find(b"\r\n\r\n")
                    if header_end >= 0:
                        jpg_data = frame_data[header_end + 4 :]
                        jpg_start = jpg_data.find(b"\xff\xd8")
                        jpg_end = jpg_data.find(b"\xff\xd9")

                        if jpg_start >= 0 and jpg_end >= 0:
                            jpg_data = jpg_data[jpg_start : jpg_end + 2]
                            try:
                                img_array = np.frombuffer(jpg_data, dtype=np.uint8)
                                frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)
                                buffer = buffer[next_boundary:]
                                if frame is not None:
                                    return frame
                                else:
                                    logger.warning("Failed to decode JPEG")
                                    continue
                            except Exception as e:
                                logger.warning(f"JPEG decode error: {e}")
                                buffer = buffer[next_boundary:]
                                continue

                    buffer = buffer[next_boundary:]

    async def close(self):
        if self._response:
            self._response.close()
        if self._session:
            await self._session.close()


class VideoRecorder:
    def __init__(
        self,
        event_emitter: EventEmitter,
        workspace: Workspace,
        session_logger: "SessionLogger | None" = None,
        auto_subscribe: bool = False,
    ):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.session_logger = session_logger

        self.stream_url = self.config.esp32cam.stream_url
        self.mjpeg_parser: Optional[MJPEGStreamParser] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None

        self.buffer = VideoBuffer(
            buffer_seconds=self.config.esp32cam.pre_buffer_seconds,
            fps=15,
        )

        self.state = VideoState.IDLE
        self.current_recording: Optional[VideoRecording] = None
        self.writer: Optional[cv2.VideoWriter] = None
        self.recorded_fps: int = 15
        self.writer_width: int = 0
        self.writer_height: int = 0
        self._state_lock = threading.Lock()

        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
        self._frame_number = 0
        self._lock = threading.Lock()
        self._reconnect_attempts = 0
        self._max_reconnect_attempts = 5
        self._last_frame_time: Optional[float] = None
        self._frame_timeout = 30.0
        self._current_session_id: Optional[str] = None
        self._no_frame_warning_threshold = 30.0
        self._last_no_frame_warning: Optional[float] = None
        self._recording_gap: Optional[RecordingGap] = None
        self._gap_start_time: Optional[datetime] = None

        if auto_subscribe:
            event_emitter.on(EVENT_SESSION_START, self._on_session_start)
            event_emitter.on(EVENT_SESSION_END, self._on_session_end)

    def start(self):
        self._running = True
        self._loop = asyncio.new_event_loop()
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
        logger.info("Video recorder started")

    def stop(self):
        self._running = False
        if self._capture_thread:
            self._capture_thread.join(timeout=5)
        if self.writer:
            self.writer.release()
        logger.info("Video recorder stopped")

    def get_state(self) -> VideoState:
        with self._state_lock:
            return self.state

    def set_state(self, state: VideoState):
        with self._state_lock:
            self.state = state

    def _capture_loop(self):
        asyncio.set_event_loop(self._loop)
        self._loop.run_until_complete(self._async_capture_loop())

    async def _async_capture_loop(self):
        frame_count = 0
        while self._running:
            try:
                if self.mjpeg_parser is None:
                    await self._connect_with_backoff()

                if self._last_frame_time:
                    elapsed = asyncio.get_event_loop().time() - self._last_frame_time
                    if elapsed > self._no_frame_warning_threshold:
                        if (
                            not self._last_no_frame_warning
                            or asyncio.get_event_loop().time()
                            - self._last_no_frame_warning
                            > 30
                        ):
                            self._last_no_frame_warning = (
                                asyncio.get_event_loop().time()
                            )
                            logger.warning(f"No frames received for {elapsed:.1f}s")
                            if self._current_session_id and self.session_logger:
                                self.session_logger.log_warning(
                                    self._current_session_id,
                                    "VideoRecorder",
                                    f"No frames from ESP32 for {elapsed:.1f}s - stream may be disconnected",
                                )

                frame = await self.mjpeg_parser.read_frame()
                if frame is None:
                    logger.warning("Failed to read frame, reconnecting...")
                    if self._current_session_id and self.session_logger:
                        self.session_logger.log_warning(
                            self._current_session_id,
                            "VideoRecorder",
                            "Failed to read frame, reconnecting...",
                        )

                    if self.get_state() == VideoState.RECORDING:
                        if self._gap_start_time is None:
                            self._gap_start_time = datetime.now()
                            logger.warning(
                                f"Recording gap started at {self._gap_start_time}"
                            )
                            if self.session_logger and self._current_session_id:
                                self.session_logger.log_warning(
                                    self._current_session_id,
                                    "VideoRecorder",
                                    "Recording gap started - stream disconnected during recording",
                                )

                    await self._reconnect()
                    continue

                self._reconnect_attempts = 0
                self._last_frame_time = asyncio.get_event_loop().time()
                self._last_no_frame_warning = None

                if self._gap_start_time and self.get_state() == VideoState.RECORDING:
                    gap_end_time = datetime.now()
                    gap_duration = (gap_end_time - self._gap_start_time).total_seconds()

                    logger.info(
                        f"Recording gap ended - duration: {gap_duration:.1f}s, resuming frame capture"
                    )
                    if self.session_logger and self._current_session_id:
                        self.session_logger.log_video_event(
                            self._current_session_id,
                            "Recording gap ended",
                            f"Duration: {gap_duration:.1f}s, stream reconnected",
                        )

                    if self.current_recording:
                        gap = RecordingGap(
                            start_time=self._gap_start_time,
                            end_time=gap_end_time,
                            duration=gap_duration,
                            reconnect_attempts=self._reconnect_attempts,
                        )
                        self.current_recording.recording_gaps.append(gap)

                    self._gap_start_time = None

                frame_count += 1
                if frame_count % 30 == 0:
                    logger.info(f"Captured {frame_count} frames")

                timestamp = datetime.now()
                with self._lock:
                    self._frame_number += 1
                    frame_num = self._frame_number

                self.buffer.add_frame(frame, timestamp, frame_num)

                if self.get_state() == VideoState.RECORDING and self.writer is not None:
                    if self.writer_width > 0 and self.writer_height > 0:
                        if frame.shape[:2][::-1] != (
                            self.writer_width,
                            self.writer_height,
                        ):
                            frame = cv2.resize(
                                frame, (self.writer_width, self.writer_height)
                            )
                    self.writer.write(frame)
                    if self.current_recording:
                        self.current_recording.frame_count += 1

            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.error(f"Capture error: {e}")
                if self._current_session_id and self.session_logger:
                    self.session_logger.log_error(
                        self._current_session_id, "VideoRecorder", f"Capture error: {e}"
                    )
                await self._reconnect()

        # Clean up parser when loop exits
        if self.mjpeg_parser:
            await self.mjpeg_parser.close()
            self.mjpeg_parser = None

    async def _connect_with_backoff(self):
        base_delay = self.config.esp32cam.reconnect_delay
        max_delay = base_delay * 10

        while self._reconnect_attempts < self._max_reconnect_attempts:
            try:
                await self._connect()
                self._reconnect_attempts = 0
                return
            except Exception as e:
                self._reconnect_attempts += 1
                delay = min(
                    base_delay * (2 ** (self._reconnect_attempts - 1)), max_delay
                )
                logger.warning(
                    f"Connection attempt {self._reconnect_attempts}/{self._max_reconnect_attempts} "
                    f"failed: {e}, retrying in {delay:.1f}s"
                )
                if self._current_session_id and self.session_logger:
                    self.session_logger.log_warning(
                        self._current_session_id,
                        "VideoRecorder",
                        f"Connection attempt {self._reconnect_attempts}/{self._max_reconnect_attempts} "
                        f"failed: {e}, retrying in {delay:.1f}s",
                    )
                await asyncio.sleep(delay)

        logger.error(f"Max reconnect attempts ({self._max_reconnect_attempts}) reached")
        if self._current_session_id and self.session_logger:
            self.session_logger.log_error(
                self._current_session_id,
                "VideoRecorder",
                f"Max reconnect attempts ({self._max_reconnect_attempts}) reached - stream unavailable",
            )
        raise RuntimeError("Failed to connect after max attempts")

    async def _connect(self):
        logger.info(f"Connecting to stream: {self.stream_url}")
        self.mjpeg_parser = MJPEGStreamParser(
            self.stream_url, timeout=self._frame_timeout
        )
        await self.mjpeg_parser.connect()

        current_state = self.get_state()
        if current_state == VideoState.RECORDING:
            logger.info(
                "Stream reconnected during recording - continuing to append frames"
            )
        elif current_state != VideoState.RECORDING:
            self.set_state(VideoState.BUFFERING)
            logger.info("Connected to stream, buffering...")

        self._last_frame_time = asyncio.get_event_loop().time()

    async def _reconnect(self):
        was_recording = self.get_state() == VideoState.RECORDING

        if self.mjpeg_parser:
            await self.mjpeg_parser.close()
        self.mjpeg_parser = None

        base_delay = self.config.esp32cam.reconnect_delay
        max_delay = base_delay * 10

        while self._reconnect_attempts < self._max_reconnect_attempts:
            self._reconnect_attempts += 1
            delay = min(base_delay * (2 ** (self._reconnect_attempts - 1)), max_delay)

            logger.info(
                f"Reconnecting in {delay:.1f}s (attempt {self._reconnect_attempts}/{self._max_reconnect_attempts})"
            )
            if self._current_session_id and self.session_logger:
                self.session_logger.log_warning(
                    self._current_session_id,
                    "VideoRecorder",
                    f"Reconnecting in {delay:.1f}s (attempt {self._reconnect_attempts}/{self._max_reconnect_attempts})",
                )
            await asyncio.sleep(delay)

            try:
                await self._connect()
                self._reconnect_attempts = 0

                if was_recording and self._gap_start_time:
                    logger.info(
                        "Stream reconnected during recording - will continue appending frames"
                    )

                return
            except Exception as e:
                logger.error(f"Reconnection attempt failed: {e}")
                if self._current_session_id and self.session_logger:
                    self.session_logger.log_error(
                        self._current_session_id,
                        "VideoRecorder",
                        f"Reconnection attempt failed: {e}",
                    )

        logger.error(f"Max reconnect attempts reached, stream unavailable")
        if self._current_session_id and self.session_logger:
            self.session_logger.log_error(
                self._current_session_id,
                "VideoRecorder",
                f"Max reconnect attempts reached - ESP32 stream unavailable",
            )

        if was_recording and self._gap_start_time:
            gap_end_time = datetime.now()
            gap_duration = (gap_end_time - self._gap_start_time).total_seconds()

            if self.current_recording:
                gap = RecordingGap(
                    start_time=self._gap_start_time,
                    end_time=gap_end_time,
                    duration=gap_duration,
                    reconnect_attempts=self._reconnect_attempts,
                )
                self.current_recording.recording_gaps.append(gap)

            logger.warning(
                f"Recording gap finalized at {gap_end_time} (duration: {gap_duration:.1f}s) - stream unavailable"
            )
            self._gap_start_time = None

    async def _on_session_start(self, session):
        self._current_session_id = session.id
        session_path = self.workspace.get_session_path(session.id)
        if not session_path:
            logger.error(f"No session path for {session.id}")
            if self.session_logger:
                self.session_logger.log_error(
                    session.id, "VideoRecorder", f"No session path for {session.id}"
                )
            return

        video_path = session_path / "video.mp4"

        if self.mjpeg_parser is None:
            logger.error("Stream not connected")
            if self.session_logger:
                self.session_logger.log_error(
                    session.id, "VideoRecorder", "Stream not connected"
                )
            return

        last_frame = self.buffer.get_last_frame()
        if last_frame is not None:
            height, width = last_frame.shape[:2]
        else:
            width = 640
            height = 480

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self.writer = cv2.VideoWriter(
            str(video_path),
            fourcc,
            self.recorded_fps,
            (width, height),
        )
        self.writer_width = width
        self.writer_height = height

        if not self.writer.isOpened():
            logger.error("Failed to open video writer")
            if self.session_logger:
                self.session_logger.log_error(
                    session.id, "VideoRecorder", "Failed to open video writer"
                )
            return

        pre_frames = self.buffer.get_frames()
        pre_frame_count = 0
        for frame, _ in pre_frames:
            if frame.shape[:2][::-1] != (width, height):
                resized = cv2.resize(frame, (width, height))
                self.writer.write(resized)
            else:
                self.writer.write(frame)
            pre_frame_count += 1

        pre_buffer_duration = pre_frame_count / self.recorded_fps

        self.current_recording = VideoRecording(
            session_id=session.id,
            start_time=datetime.now(),
            output_path=str(video_path),
            pre_buffer_seconds=pre_buffer_duration,
        )

        self.set_state(VideoState.RECORDING)
        logger.info(
            f"Started recording: {video_path} (pre-buffer: {pre_buffer_duration:.1f}s)"
        )

        if self.session_logger:
            self.session_logger.log_video_event(
                session.id,
                "Recording started",
                f"Path: {video_path}, Pre-buffer: {pre_buffer_duration:.1f}s, Resolution: {width}x{height}",
            )

    async def _on_session_end(self, session):
        if self._gap_start_time and self.current_recording:
            gap_end_time = datetime.now()
            gap_duration = (gap_end_time - self._gap_start_time).total_seconds()

            gap = RecordingGap(
                start_time=self._gap_start_time,
                end_time=gap_end_time,
                duration=gap_duration,
                reconnect_attempts=self._reconnect_attempts,
            )
            self.current_recording.recording_gaps.append(gap)
            logger.warning(
                f"Recording gap finalized at session end (duration: {gap_duration:.1f}s)"
            )
            self._gap_start_time = None

        if self.writer:
            self.writer.release()
            self.writer = None
            self.writer_width = 0
            self.writer_height = 0

        if self.current_recording:
            self.current_recording.end_time = datetime.now()
            self.current_recording.duration = (
                self.current_recording.end_time - self.current_recording.start_time
            ).total_seconds()

            metadata_path = Path(self.current_recording.output_path).with_suffix(
                ".json"
            )
            with open(metadata_path, "w") as f:
                json.dump(self.current_recording.model_dump(), f, indent=2, default=str)

            total_gap_duration = sum(
                g.duration for g in self.current_recording.recording_gaps
            )

            logger.info(
                f"Stopped recording: {self.current_recording.output_path} "
                f"(duration: {self.current_recording.duration:.1f}s, "
                f"frames: {self.current_recording.frame_count}, "
                f"gaps: {len(self.current_recording.recording_gaps)}, "
                f"gap_time: {total_gap_duration:.1f}s)"
            )

            if self.session_logger:
                gap_summary = ""
                if self.current_recording.recording_gaps:
                    gap_summary = f", Gaps: {len(self.current_recording.recording_gaps)} ({total_gap_duration:.1f}s)"

                self.session_logger.log_video_event(
                    session.id,
                    "Recording stopped",
                    f"Duration: {self.current_recording.duration:.1f}s, "
                    f"Frames: {self.current_recording.frame_count}{gap_summary}, "
                    f"Path: {self.current_recording.output_path}",
                )

            video_path = Path(self.current_recording.output_path)
            if video_path.exists():
                threading.Thread(
                    target=transcode_to_h264, args=(video_path,), daemon=True
                ).start()
                if self.session_logger:
                    self.session_logger.log_video_event(
                        session.id,
                        "Transcoding started",
                        f"Converting to H.264: {video_path}",
                    )

        self.current_recording = None
        self._current_session_id = None
        self._reconnect_attempts = 0
        self.set_state(VideoState.BUFFERING)
