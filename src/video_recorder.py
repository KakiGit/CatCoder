import cv2
import threading
import asyncio
import time
import json
from datetime import datetime
from pathlib import Path
from typing import Optional
import logging
import numpy as np

from src.video_buffer import VideoBuffer
from src.video_types import VideoState, VideoRecording
from src.events import EventEmitter, EVENT_SESSION_START, EVENT_SESSION_END
from src.config import get_config
from src.workspace import Workspace

logger = logging.getLogger(__name__)


class VideoRecorder:
    def __init__(self, event_emitter: EventEmitter, workspace: Workspace):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace

        self.stream_url = self.config.esp32cam.stream_url
        self.cap: Optional[cv2.VideoCapture] = None

        self.buffer = VideoBuffer(
            buffer_seconds=self.config.esp32cam.pre_buffer_seconds,
            fps=15,
        )

        self.state = VideoState.IDLE
        self.current_recording: Optional[VideoRecording] = None
        self.writer: Optional[cv2.VideoWriter] = None
        self.recorded_fps: int = 15

        self._capture_thread: Optional[threading.Thread] = None
        self._running = False
        self._frame_number = 0
        self._lock = threading.Lock()

        event_emitter.on(EVENT_SESSION_START, self._on_session_start)
        event_emitter.on(EVENT_SESSION_END, self._on_session_end)

    def start(self):
        self._running = True
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
        logger.info("Video recorder started")

    def stop(self):
        self._running = False
        if self._capture_thread:
            self._capture_thread.join(timeout=5)
        if self.cap:
            self.cap.release()
        if self.writer:
            self.writer.release()
        logger.info("Video recorder stopped")

    def _capture_loop(self):
        while self._running:
            try:
                if self.cap is None or not self.cap.isOpened():
                    self._connect()

                ret, frame = self.cap.read()
                if not ret:
                    logger.warning("Failed to read frame, reconnecting...")
                    self._reconnect()
                    continue

                timestamp = datetime.now()
                with self._lock:
                    self._frame_number += 1
                    frame_num = self._frame_number

                self.buffer.add_frame(frame, timestamp, frame_num)

                if self.state == VideoState.RECORDING and self.writer is not None:
                    self.writer.write(frame)
                    if self.current_recording:
                        self.current_recording.frame_count += 1

            except Exception as e:
                logger.error(f"Capture error: {e}")
                self._reconnect()

    def _connect(self):
        logger.info(f"Connecting to stream: {self.stream_url}")
        self.cap = cv2.VideoCapture(self.stream_url)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)

        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot connect to stream: {self.stream_url}")

        self.state = VideoState.BUFFERING
        logger.info("Connected to stream, buffering...")

    def _reconnect(self):
        if self.cap:
            self.cap.release()
        self.cap = None
        time.sleep(self.config.esp32cam.reconnect_delay)
        try:
            self._connect()
        except Exception as e:
            logger.error(f"Reconnection failed: {e}")

    async def _on_session_start(self, session):
        session_path = self.workspace.get_session_path(session.id)
        if not session_path:
            logger.error(f"No session path for {session.id}")
            return

        video_path = session_path / "video.mp4"

        if self.cap is None or not self.cap.isOpened():
            logger.error("Stream not connected")
            return

        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

        if width <= 0 or height <= 0:
            width = 640
            height = 480

        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        self.writer = cv2.VideoWriter(
            str(video_path),
            fourcc,
            self.recorded_fps,
            (width, height),
        )

        if not self.writer.isOpened():
            logger.error("Failed to open video writer")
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

        self.state = VideoState.RECORDING
        logger.info(
            f"Started recording: {video_path} (pre-buffer: {pre_buffer_duration:.1f}s)"
        )

    async def _on_session_end(self, session):
        if self.writer:
            self.writer.release()
            self.writer = None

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

            logger.info(
                f"Stopped recording: {self.current_recording.output_path} "
                f"(duration: {self.current_recording.duration:.1f}s, "
                f"frames: {self.current_recording.frame_count})"
            )

        self.current_recording = None
        self.state = VideoState.BUFFERING
