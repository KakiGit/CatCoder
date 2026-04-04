# Feature: Webpage Recording

**Priority:** Medium  
**Dependencies:** None (can develop independently)  
**Estimated Effort:** Medium

---

## Overview

Record the webpage being coded during a session by capturing screenshots at regular intervals.

---

## File Structure

```
button-coder/
└── src/
    ├── webpage_recorder.py     # Main recording logic
    └── webpage_types.py        # Webpage recording types
```

---

## Dependencies

```
playwright>=1.40.0
Pillow>=10.0.0
```

---

## Recording Approaches

### Recommended: Playwright Screenshots

- Headless browser takes screenshots every N seconds
- Store as PNG sequence
- Create timeline JSON with timestamps
- Simple and reliable

### Alternative: Puppeteer

- Similar to Playwright but Node.js
- Would require Node subprocess

### Alternative: Browser DevTools Protocol

- Lower level, more control
- More complex

---

## Webpage Types (webpage_types.py)

```python
from pydantic import BaseModel
from datetime import datetime
from pathlib import Path
from typing import Optional
from enum import Enum

class WebpageState(str, Enum):
    IDLE = "idle"
    RECORDING = "recording"
    STOPPING = "stopping"

class WebpageFrame(BaseModel):
    timestamp: datetime
    frame_number: int
    filename: str
    code_hash: Optional[str] = None  # Hash of current code

class WebpageRecording(BaseModel):
    session_id: str
    start_time: datetime
    end_time: Optional[datetime] = None
    output_dir: Path
    frames: list[WebpageFrame] = []
    timeline_path: Optional[Path] = None
    
    @property
    def frame_count(self) -> int:
        return len(self.frames)
```

---

## Webpage Recorder (webpage_recorder.py)

```python
import asyncio
from datetime import datetime
from pathlib import Path
from playwright.async_api import async_playwright, Page, Browser
from src.webpage_types import WebpageState, WebpageRecording, WebpageFrame
from src.events import EventEmitter, EVENT_SESSION_START, EVENT_SESSION_END
from src.config import get_config
import logging
import hashlib

logger = logging.getLogger(__name__)

class WebpageRecorder:
    """Records webpage screenshots during sessions."""
    
    def __init__(self, event_emitter: EventEmitter, workspace):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        
        # Playwright
        self._playwright = None
        self._browser: Browser | None = None
        self._page: Page | None = None
        
        # Recording state
        self.state = WebpageState.IDLE
        self.current_recording: WebpageRecording | None = None
        self._record_task: asyncio.Task | None = None
        self._frame_number = 0
        
        # Register event handlers
        event_emitter.on(EVENT_SESSION_START, self.on_session_start)
        event_emitter.on(EVENT_SESSION_END, self.on_session_end)
    
    async def start(self):
        """Initialize Playwright browser."""
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(headless=True)
        self._page = await self._browser.new_page()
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
        
        await self._page.goto(url, wait_until="networkidle")
        logger.info(f"Loaded page: {url}")
    
    async def on_session_start(self, session):
        """Handle session start - begin recording."""
        session_path = self.workspace.get_session_path(session.id)
        if not session_path:
            logger.error(f"No session path for {session.id}")
            return
        
        webpage_dir = session_path / "webpage"
        webpage_dir.mkdir(exist_ok=True)
        
        self.current_recording = WebpageRecording(
            session_id=session.id,
            start_time=datetime.now(),
            output_dir=webpage_dir
        )
        
        self._frame_number = 0
        self.state = WebpageState.RECORDING
        
        # Start recording loop
        self._record_task = asyncio.create_task(self._record_loop())
        
        logger.info(f"Started webpage recording: {session.id}")
    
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
            logger.info(f"Stopped webpage recording: {self.current_recording.frame_count} frames")
        
        self.current_recording = None
        self.state = WebpageState.IDLE
    
    async def _record_loop(self):
        """Main recording loop."""
        try:
            while self.state == WebpageState.RECORDING:
                await self._capture_frame()
                await asyncio.sleep(self.config.webpage_recorder.interval)
        except asyncio.CancelledError:
            # Capture one last frame
            await self._capture_frame()
            raise
    
    async def _capture_frame(self):
        """Capture a single screenshot."""
        if not self._page or not self.current_recording:
            return
        
        timestamp = datetime.now()
        frame_number = self._frame_number
        filename = f"frame_{frame_number:05d}.{self.config.webpage_recorder.output_format}"
        filepath = self.current_recording.output_dir / filename
        
        # Take screenshot
        await self._page.screenshot(path=str(filepath))
        
        # Optionally get current code hash
        code_hash = None
        try:
            # This assumes the webpage exposes code in some way
            # Adjust based on how opencode serves the webpage
            content = await self._page.content()
            code_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        except Exception as e:
            logger.warning(f"Could not get code hash: {e}")
        
        # Record frame
        frame = WebpageFrame(
            timestamp=timestamp,
            frame_number=frame_number,
            filename=filename,
            code_hash=code_hash
        )
        
        self.current_recording.frames.append(frame)
        self._frame_number += 1
        
        logger.debug(f"Captured frame {frame_number}")
    
    async def _save_timeline(self):
        """Save the timeline JSON."""
        if not self.current_recording:
            return
        
        timeline_path = self.current_recording.output_dir / "timeline.json"
        self.current_recording.timeline_path = timeline_path
        
        import json
        with open(timeline_path, 'w') as f:
            json.dump(self.current_recording.model_dump(), f, indent=2, default=str)
        
        logger.info(f"Saved timeline: {timeline_path}")
```

---

## Integration with Opencode

To capture the webpage being coded by opencode:

```python
class WebpageRecorder:
    # ... existing code ...
    
    async def set_opencode_page(self, session_id: str):
        """
        Navigate to the opencode-served webpage.
        This assumes opencode serves the webpage at a predictable URL.
        """
        # Opencode might serve the webpage at:
        # http://localhost:3000/preview/{session_id}
        # or similar
        
        url = f"{self.config.opencode.api_url}/preview/{session_id}"
        await self.load_page(url)
```

---

## Alternative: Capture from File

If opencode writes code to a file:

```python
async def _capture_from_file(self, code_path: Path):
    """Capture screenshot from local HTML file."""
    if not self._page:
        return
    
    file_url = f"file://{code_path.absolute()}"
    await self._page.goto(file_url)
    await self._capture_frame()
```

---

## Main Integration

```python
# In main.py
from src.webpage_recorder import WebpageRecorder

async def main():
    # ... existing code ...
    
    webpage_recorder = WebpageRecorder(event_emitter, workspace)
    await webpage_recorder.start()
    
    # Set the page to record (opencode preview)
    # This should be done when opencode creates the webpage
    # await webpage_recorder.set_opencode_page(session_id)
    
    try:
        await server.serve()
    finally:
        await webpage_recorder.stop()
        video_recorder.stop()
        button_handler.disconnect()
```

---

## Timeline Format

The `timeline.json` file structure:

```json
{
  "session_id": "20260404153045",
  "start_time": "2026-04-04T15:30:45.123456",
  "end_time": "2026-04-04T15:31:15.789012",
  "output_dir": "/path/to/workspace/20260404153045/webpage",
  "frames": [
    {
      "timestamp": "2026-04-04T15:30:45.500000",
      "frame_number": 0,
      "filename": "frame_00000.png",
      "code_hash": "a1b2c3d4"
    },
    {
      "timestamp": "2026-04-04T15:30:46.500000",
      "frame_number": 1,
      "filename": "frame_00001.png",
      "code_hash": "e5f6g7h8"
    }
  ],
  "timeline_path": "/path/to/workspace/20260404153045/webpage/timeline.json"
}
```

---

## Tasks

- [ ] Create `src/webpage_types.py` with recording models
- [ ] Create `src/webpage_recorder.py` with Playwright integration
- [ ] Implement screenshot capture loop
- [ ] Implement timeline saving
- [ ] Add code hash detection for change detection
- [ ] Integrate with opencode preview URL
- [ ] Add viewport size configuration
- [ ] Handle page navigation during recording
- [ ] Add error handling for page load failures
- [ ] Write unit tests

---

## Testing

```python
# Test webpage recorder independently
import asyncio
from src.webpage_recorder import WebpageRecorder
from src.events import EventEmitter
from src.workspace import Workspace

async def test():
    recorder = WebpageRecorder(EventEmitter(), Workspace())
    await recorder.start()
    
    # Load a test page
    await recorder.load_page("https://example.com")
    
    # Simulate session
    session = type('Session', (), {'id': 'test_session'})()
    await recorder.on_session_start(session)
    
    # Wait for some frames
    await asyncio.sleep(5)
    
    # End session
    await recorder.on_session_end(session)
    await recorder.stop()

asyncio.run(test())
```

---

## Notes

- Playwright requires initial setup: `playwright install chromium`
- Screenshot interval should match session needs (1-2 seconds typical)
- Consider viewport size for consistent screenshots
- May need to handle dynamic content (wait for load)
- Code hash helps identify when actual changes occurred
- Could also capture DevTools screenshots for higher quality