from collections import deque
from datetime import datetime
from typing import Optional
import threading
import logging
import numpy as np

from src.video_types import VideoFrame

logger = logging.getLogger(__name__)


class VideoBuffer:
    def __init__(self, buffer_seconds: int = 10, fps: int = 15):
        self.buffer_seconds = buffer_seconds
        self.fps = fps
        self.max_frames = buffer_seconds * fps
        self._buffer: deque[tuple[np.ndarray, VideoFrame]] = deque(
            maxlen=self.max_frames
        )
        self._lock = threading.Lock()

    def add_frame(self, frame: np.ndarray, timestamp: datetime, frame_number: int):
        with self._lock:
            video_frame = VideoFrame(
                timestamp=timestamp,
                frame_number=frame_number,
            )
            self._buffer.append((frame.copy(), video_frame))

    def get_frames(self) -> list[tuple[np.ndarray, VideoFrame]]:
        with self._lock:
            return list(self._buffer)

    def get_last_frame(self) -> Optional[np.ndarray]:
        with self._lock:
            if len(self._buffer) > 0:
                return self._buffer[-1][0]
            return None

    def clear(self):
        with self._lock:
            self._buffer.clear()

    @property
    def frame_count(self) -> int:
        with self._lock:
            return len(self._buffer)

    @property
    def duration_seconds(self) -> float:
        return self.frame_count / self.fps if self.fps > 0 else 0.0
