# Feature: Video Recording Pipeline

**Priority:** High  
**Dependencies:** ESP32-CAM Setup, Server Core  
**Estimated Effort:** Large

---

## Overview

Capture video from ESP32-CAM with 10-second pre-buffer, record during sessions, and save to workspace.

---

## File Structure

```
button-coder/
└── src/
    ├── video_buffer.py         # Circular buffer for pre-recording
    ├── video_recorder.py       # Main recording logic
    └── video_types.py          # Video-related types
```

---

## Dependencies

```
opencv-python>=4.8.0       # Video capture and processing
numpy>=1.24.0
av>=10.0.0                 # Alternative: PyAV for FFmpeg integration
```

---

## Video Types (video_types.py)

```python
from pydantic import BaseModel
from datetime import datetime
from pathlib import Path
from typing import Optional
from enum import Enum

class VideoState(str, Enum):
    IDLE = "idle"
    BUFFERING = "buffering"
    RECORDING = "recording"
    STOPPING = "stopping"

class VideoFrame(BaseModel):
    data: bytes
    timestamp: datetime
    frame_number: int

class VideoRecording(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    output_path: Path
    frame_count: int = 0
    duration: float = 0.0
```

---

## Video Buffer (video_buffer.py)

Circular buffer to capture pre-roll frames:

```python
from collections import deque
from datetime import datetime
import threading
import cv2
import logging
from src.video_types import VideoFrame, VideoState
from src.config import get_config

logger = logging.getLogger(__name__)

class VideoBuffer:
    """Circular buffer for pre-recording frames."""
    
    def __init__(self, buffer_seconds: int = 10, fps: int = 15):
        self.buffer_seconds = buffer_seconds
        self.fps = fps
        self.max_frames = buffer_seconds * fps
        self._buffer: deque[VideoFrame] = deque(maxlen=self.max_frames)
        self._lock = threading.Lock()
        self.state = VideoState.IDLE
    
    def add_frame(self, frame_data: bytes, timestamp: datetime, frame_number: int):
        """Add a frame to the buffer."""
        with self._lock:
            self._buffer.append(VideoFrame(
                data=frame_data,
                timestamp=timestamp,
                frame_number=frame_number
            ))
    
    def get_frames(self) -> list[VideoFrame]:
        """Get all buffered frames (for pre-roll)."""
        with self._lock:
            return list(self._buffer)
    
    def clear(self):
        """Clear the buffer."""
        with self._lock:
            self._buffer.clear()
    
    @property
    def frame_count(self) -> int:
        with self._lock:
            return len(self._buffer)
```

---

## Video Recorder (video_recorder.py)

Main recording logic:

```python
import cv2
import threading
import asyncio
from datetime import datetime
from pathlib import Path
from src.video_buffer import VideoBuffer
from src.video_types import VideoState, VideoRecording
from src.events import EventEmitter, EVENT_SESSION_START, EVENT_SESSION_END
from src.config import get_config
import logging

logger = logging.getLogger(__name__)

class VideoRecorder:
    """Records video from ESP32-CAM with pre-buffer."""
    
    def __init__(self, event_emitter: EventEmitter, workspace):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        
        # Video capture
        self.stream_url = self.config.esp32cam.stream_url
        self.cap: cv2.VideoCapture | None = None
        
        # Buffer for pre-recording
        self.buffer = VideoBuffer(
            buffer_seconds=self.config.esp32cam.pre_buffer_seconds,
            fps=15
        )
        
        # Recording state
        self.state = VideoState.IDLE
        self.current_recording: VideoRecording | None = None
        self.writer: cv2.VideoWriter | None = None
        
        # Threads
        self._capture_thread: threading.Thread | None = None
        self._running = False
        self._frame_number = 0
        
        # Register event handlers
        event_emitter.on(EVENT_SESSION_START, self.on_session_start)
        event_emitter.on(EVENT_SESSION_END, self.on_session_end)
    
    def start(self):
        """Start the capture thread."""
        self._running = True
        self._capture_thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._capture_thread.start()
        logger.info("Video recorder started")
    
    def stop(self):
        """Stop the capture thread."""
        self._running = False
        if self._capture_thread:
            self._capture_thread.join(timeout=5)
        if self.cap:
            self.cap.release()
        if self.writer:
            self.writer.release()
        logger.info("Video recorder stopped")
    
    def _capture_loop(self):
        """Main capture loop running in separate thread."""
        while self._running:
            try:
                if not self.cap or not self.cap.isOpened():
                    self._connect()
                
                ret, frame = self.cap.read()
                if not ret:
                    logger.warning("Failed to read frame, reconnecting...")
                    self._reconnect()
                    continue
                
                timestamp = datetime.now()
                self._frame_number += 1
                
                # Add to buffer
                ret, encoded = cv2.imencode('.jpg', frame)
                if ret:
                    self.buffer.add_frame(
                        encoded.tobytes(),
                        timestamp,
                        self._frame_number
                    )
                
                # If recording, write to file
                if self.state == VideoState.RECORDING and self.writer:
                    self.writer.write(frame)
                    self.current_recording.frame_count += 1
                
            except Exception as e:
                logger.error(f"Capture error: {e}")
                self._reconnect()
    
    def _connect(self):
        """Connect to ESP32-CAM stream."""
        logger.info(f"Connecting to stream: {self.stream_url}")
        self.cap = cv2.VideoCapture(self.stream_url)
        self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        
        if not self.cap.isOpened():
            raise RuntimeError(f"Cannot connect to stream: {self.stream_url}")
        
        self.state = VideoState.BUFFERING
        logger.info("Connected to stream, buffering...")
    
    def _reconnect(self):
        """Reconnect after failure."""
        if self.cap:
            self.cap.release()
        self.cap = None
        import time
        time.sleep(self.config.esp32cam.reconnect_delay)
        self._connect()
    
    async def on_session_start(self, session):
        """Handle session start - begin recording."""
        session_path = self.workspace.get_session_path(session.id)
        if not session_path:
            logger.error(f"No session path for {session.id}")
            return
        
        video_path = session_path / "video.mp4"
        
        # Get video properties from stream
        if not self.cap or not self.cap.isOpened():
            logger.error("Stream not connected")
            return
        
        width = int(self.cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        height = int(self.cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = 15  # ESP32-CAM typical fps
        
        # Create video writer
        fourcc = cv2.VideoWriter_fourcc(*'mp4v')
        self.writer = cv2.VideoWriter(
            str(video_path),
            fourcc,
            fps,
            (width, height)
        )
        
        # Write pre-buffer frames
        pre_frames = self.buffer.get_frames()
        for frame in pre_frames:
            # Decode JPEG back to frame
            img_array = cv2.imdecode(
                cv2.VideoCapture(frame.data).read()[1],
                cv2.IMREAD_COLOR
            ) if frame.data else None
            
            # Simpler approach: store raw frames in buffer
            # For now, we'll note the pre-buffer duration
            pass
        
        self.current_recording = VideoRecording(
            session_id=session.id,
            start_time=datetime.now(),
            output_path=video_path
        )
        
        self.state = VideoState.RECORDING
        logger.info(f"Started recording: {video_path}")
    
    async def on_session_end(self, session):
        """Handle session end - stop recording."""
        if self.writer:
            self.writer.release()
            self.writer = None
        
        if self.current_recording:
            self.current_recording.end_time = datetime.now()
            self.current_recording.duration = (
                self.current_recording.end_time - 
                self.current_recording.start_time
            ).total_seconds()
            
            # Save recording metadata
            import json
            metadata_path = self.current_recording.output_path.with_suffix('.json')
            with open(metadata_path, 'w') as f:
                json.dump(self.current_recording.model_dump(), f, indent=2, default=str)
            
            logger.info(f"Stopped recording: {self.current_recording.output_path}")
            logger.info(f"Duration: {self.current_recording.duration}s, "
                       f"Frames: {self.current_recording.frame_count}")
        
        self.current_recording = None
        self.state = VideoState.BUFFERING
```

---

## Alternative Implementation: FFmpeg

Using FFmpeg subprocess for better performance:

```python
import subprocess
from pathlib import Path

class FFmpegVideoRecorder:
    """Video recorder using FFmpeg subprocess."""
    
    def __init__(self):
        self.process: subprocess.Popen | None = None
    
    def start_recording(self, stream_url: str, output_path: Path, pre_buffer_file: Path = None):
        """Start recording with optional pre-buffer."""
        cmd = [
            'ffmpeg',
            '-y',  # Overwrite output
            '-i', stream_url,
            '-c:v', 'libx264',
            '-preset', 'ultrafast',
            '-f', 'mp4',
            str(output_path)
        ]
        
        if pre_buffer_file:
            # Concatenate pre-buffer with live stream
            pass
        
        self.process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
    
    def stop_recording(self):
        """Stop recording gracefully."""
        if self.process:
            self.process.stdin.write(b'q')
            self.process.wait(timeout=10)
```

---

## Pre-Buffer with FFmpeg (Better Approach)

```
# Run continuous stream capture
ffmpeg -i http://esp32cam:81/stream -c copy -f segment -segment_time 10 -segment_wrap 2 buffer%03d.mp4

# When session starts, concatenate recent segments with live stream
ffmpeg -f concat -i "buffer_segments.txt" -i http://esp32cam:81/stream -c copy output.mp4
```

---

## Integration

Update `main.py`:

```python
from src.video_recorder import VideoRecorder

async def main():
    # ... existing code ...
    
    video_recorder = VideoRecorder(event_emitter, workspace)
    video_recorder.start()
    
    try:
        await server.serve()
    finally:
        video_recorder.stop()
        button_handler.disconnect()
```

---

## Tasks

- [ ] Create `src/video_types.py` with video models
- [ ] Create `src/video_buffer.py` with circular buffer
- [ ] Create `src/video_recorder.py` with OpenCV approach
- [ ] Test connection to ESP32-CAM stream
- [ ] Implement pre-buffer writing
- [ ] Handle reconnection gracefully
- [ ] Add video metadata saving
- [ ] Consider FFmpeg alternative for performance
- [ ] Add video thumbnail generation
- [ ] Test with multiple sessions

---

## Testing

```python
# Test video recorder independently
import asyncio
from src.video_buffer import VideoBuffer
from src.video_recorder import VideoRecorder

# Test buffer
buffer = VideoBuffer(buffer_seconds=5, fps=15)
print(f"Max frames: {buffer.max_frames}")  # Should be 75

# Test recorder
recorder = VideoRecorder(EventEmitter(), workspace)
recorder.start()
# Press button to start session
# Wait 30 seconds for session to end
# Check workspace/<session_id>/video.mp4
```

---

## Notes

- OpenCV approach is simpler but may have latency
- FFmpeg approach is more efficient but complex
- Consider using PyAV for better Python integration
- Pre-buffer requires careful timestamp handling
- Test with actual ESP32-CAM hardware
- Handle stream disconnection gracefully