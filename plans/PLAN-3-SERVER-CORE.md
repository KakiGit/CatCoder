# Feature: Server Core (Button Handling & Session Management)

**Priority:** High  
**Dependencies:** Configuration System  
**Estimated Effort:** Large

---

## Overview

Core Python server handling MQTT button events, session lifecycle, audio playback, and workspace storage.

---

## File Structure

```
button-coder/
├── src/
│   ├── __init__.py
│   ├── main.py                 # Entry point
│   ├── config.py               # (from Plan 1)
│   ├── models.py               # Data models
│   ├── events.py               # Event definitions
│   ├── button_handler.py       # MQTT button handling
│   ├── session_manager.py      # Session state machine
│   ├── audio_player.py         # Audio playback
│   ├── workspace.py            # File storage
│   └── server.py               # HTTP server for dashboard
└── requirements.txt
```

---

## Dependencies

```
paho-mqtt>=2.0.0
pydub>=0.25.0
pydantic>=2.0.0
aiofiles>=23.0.0
asyncio>=3.4.3
fastapi>=0.100.0
uvicorn>=0.23.0
```

---

## Data Models (models.py)

```python
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from enum import Enum

class ButtonAction(str, Enum):
    ON = "on"
    OFF = "off"
    BRIGHTNESS_UP = "brightness_move_up"
    BRIGHTNESS_DOWN = "brightness_move_down"

class ButtonEvent(BaseModel):
    timestamp: datetime
    button_id: str
    action: ButtonAction
    session_id: Optional[str] = None

class SessionState(str, Enum):
    IDLE = "idle"
    ACTIVE = "active"
    ENDING = "ending"

class Session(BaseModel):
    id: str                          # YYYYMMDDHHMMSS
    start_time: datetime
    end_time: Optional[datetime] = None
    state: SessionState = SessionState.IDLE
    button_events: list[ButtonEvent] = []
    video_path: Optional[str] = None
    webpage_path: Optional[str] = None
    opencode_log: Optional[str] = None
    
    @property
    def duration(self) -> float:
        if self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return (datetime.now() - self.start_time).total_seconds()

class SessionMetadata(BaseModel):
    session: Session
    buttons_pressed: list[str]
    prompts_sent: int
    video_duration: Optional[float] = None
```

---

## Events (events.py)

```python
from typing import Callable, Awaitable
from asyncio import Event
from collections import defaultdict

EventHandler = Callable[[object], Awaitable[None]]

class EventEmitter:
    def __init__(self):
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
    
    def on(self, event_name: str, handler: EventHandler):
        self._handlers[event_name].append(handler)
    
    async def emit(self, event_name: str, data: object):
        for handler in self._handlers[event_name]:
            await handler(data)

# Event names
EVENT_BUTTON_PRESS = "button_press"
EVENT_SESSION_START = "session_start"
EVENT_SESSION_END = "session_end"
EVENT_SESSION_UPDATE = "session_update"
```

---

## Button Handler (button_handler.py)

```python
import paho.mqtt.client as mqtt
from src.config import get_config
from src.events import EventEmitter, EVENT_BUTTON_PRESS
from src.models import ButtonEvent, ButtonAction
import json
import asyncio
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class ButtonHandler:
    def __init__(self, event_emitter: EventEmitter):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self._setup_client()
    
    def _setup_client(self):
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
    
    def _on_connect(self, client, userdata, flags, rc, properties=None):
        logger.info(f"Connected to MQTT broker: {rc}")
        topic = f"{self.config.mqtt.topic_prefix}/#"
        self.client.subscribe(topic)
        logger.info(f"Subscribed to: {topic}")
    
    def _on_message(self, client, userdata, msg):
        try:
            payload = json.loads(msg.payload.decode())
            asyncio.create_task(self._handle_message(msg.topic, payload))
        except Exception as e:
            logger.error(f"Error handling message: {e}")
    
    async def _handle_message(self, topic: str, payload: dict):
        # Topic format: button-coder/<button_id>
        button_id = topic.split("/")[-1]
        
        action = payload.get("action")
        if not action:
            logger.warning(f"No action in payload: {payload}")
            return
        
        try:
            button_action = ButtonAction(action)
        except ValueError:
            logger.warning(f"Unknown action: {action}")
            return
        
        event = ButtonEvent(
            timestamp=datetime.now(),
            button_id=button_id,
            action=button_action
        )
        
        await self.event_emitter.emit(EVENT_BUTTON_PRESS, event)
        logger.info(f"Button {button_id} {action}")
    
    def connect(self):
        self.client.connect(
            self.config.mqtt.host,
            self.config.mqtt.port,
            self.config.mqtt.keepalive
        )
        self.client.loop_start()
    
    def disconnect(self):
        self.client.loop_stop()
        self.client.disconnect()
```

---

## Session Manager (session_manager.py)

```python
from src.config import get_config
from src.events import EventEmitter, EVENT_SESSION_START, EVENT_SESSION_END, EVENT_SESSION_UPDATE
from src.models import Session, SessionState, ButtonEvent
from src.workspace import Workspace
import asyncio
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

class SessionManager:
    def __init__(self, event_emitter: EventEmitter, workspace: Workspace):
        self.config = get_config()
        self.event_emitter = event_emitter
        self.workspace = workspace
        self.current_session: Session | None = None
        self._timeout_task: asyncio.Task | None = None
        self._lock = asyncio.Lock()
    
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
            state=SessionState.ACTIVE
        )
        self.current_session.button_events.append(event)
        
        # Create session folder
        self.workspace.create_session_folder(session_id)
        
        # Start recording (will be handled by video_recorder)
        await self.event_emitter.emit(EVENT_SESSION_START, self.current_session)
        
        logger.info(f"Session started: {session_id}")
        self._reset_timeout()
    
    async def _continue_session(self, event: ButtonEvent):
        self.current_session.button_events.append(event)
        await self.event_emitter.emit(EVENT_SESSION_UPDATE, self.current_session)
        self._reset_timeout()
    
    def _reset_timeout(self):
        if self._timeout_task:
            self._timeout_task.cancel()
        self._timeout_task = asyncio.create_task(self._timeout())
    
    async def _timeout(self):
        try:
            await asyncio.sleep(self.config.session.timeout_seconds)
            await self._end_session()
        except asyncio.CancelledError:
            pass
    
    async def _end_session(self):
        if self.current_session is None:
            return
        
        self.current_session.end_time = datetime.now()
        self.current_session.state = SessionState.ENDING
        
        # Save session metadata
        self.workspace.save_session_metadata(self.current_session)
        
        await self.event_emitter.emit(EVENT_SESSION_END, self.current_session)
        
        logger.info(f"Session ended: {self.current_session.id}")
        self.current_session = None
    
    def get_current_session(self) -> Session | None:
        return self.current_session
```

---

## Audio Player (audio_player.py)

```python
from src.config import get_config
from pydub import AudioSegment
from pydub.playback import play
import multiprocessing as mp
import os
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class AudioPlayer:
    def __init__(self):
        self.config = get_config()
        self._sounds: dict[str, AudioSegment] = {}
        self._load_sounds()
    
    def _load_sounds(self):
        audio_dir = Path(self.config.audio.directory)
        if not audio_dir.exists():
            logger.warning(f"Audio directory not found: {audio_dir}")
            return
        
        # Load default sound
        default_path = audio_dir / self.config.audio.default_sound
        if default_path.exists():
            self._sounds["default"] = AudioSegment.from_mp3(default_path)
        
        # Load button-specific sounds
        for button_id, button_cfg in self.config.buttons.items():
            sound_path = audio_dir / button_cfg.audio
            if sound_path.exists():
                self._sounds[button_id] = AudioSegment.from_mp3(sound_path)
            else:
                logger.warning(f"Sound not found: {sound_path}")
    
    def play(self, button_id: str):
        sound = self._sounds.get(button_id, self._sounds.get("default"))
        if sound:
            mp.Process(target=play, args=(sound,)).start()
        else:
            logger.warning(f"No sound for button: {button_id}")
```

---

## Workspace (workspace.py)

```python
from src.config import get_config
from src.models import Session
from pathlib import Path
import json
import aiofiles
import shutil
from datetime import datetime

class Workspace:
    def __init__(self):
        self.config = get_config()
        self.root = Path(self.config.server.workspace).expanduser()
        self.root.mkdir(parents=True, exist_ok=True)
    
    def create_session_folder(self, session_id: str) -> Path:
        session_dir = self.root / session_id
        session_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories
        (session_dir / "webpage").mkdir(exist_ok=True)
        
        return session_dir
    
    async def save_session_metadata(self, session: Session):
        session_dir = self.root / session.id
        metadata_path = session_dir / "metadata.json"
        
        async with aiofiles.open(metadata_path, 'w') as f:
            await f.write(session.model_dump_json(indent=2))
    
    def get_session_path(self, session_id: str) -> Path | None:
        path = self.root / session_id
        return path if path.exists() else None
    
    def list_sessions(self) -> list[str]:
        return sorted(
            [d.name for d in self.root.iterdir() if d.is_dir()],
            reverse=True
        )
    
    def cleanup_old_sessions(self):
        sessions = sorted(self.root.iterdir(), key=lambda x: x.name)
        while len(sessions) > self.config.session.max_sessions:
            oldest = sessions.pop(0)
            shutil.rmtree(oldest)
```

---

## Main (main.py)

```python
from src.config import get_config
from src.events import EventEmitter, EVENT_BUTTON_PRESS
from src.button_handler import ButtonHandler
from src.session_manager import SessionManager
from src.audio_player import AudioPlayer
from src.workspace import Workspace
from src.server import create_app
import asyncio
import uvicorn
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def main():
    config = get_config()
    
    # Initialize components
    event_emitter = EventEmitter()
    workspace = Workspace()
    audio_player = AudioPlayer()
    session_manager = SessionManager(event_emitter, workspace)
    button_handler = ButtonHandler(event_emitter)
    
    # Wire up events
    event_emitter.on(EVENT_BUTTON_PRESS, session_manager.handle_button_event)
    event_emitter.on(EVENT_BUTTON_PRESS, lambda e: audio_player.play(e.button_id))
    
    # Start MQTT client
    button_handler.connect()
    
    # Start HTTP server for dashboard
    app = create_app(workspace, session_manager)
    
    config = get_config()
    server = uvicorn.Server(
        uvicorn.Config(
            app,
            host=config.server.host,
            port=config.server.port,
            loop="asyncio"
        )
    )
    
    try:
        await server.serve()
    finally:
        button_handler.disconnect()

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Tasks

- [ ] Create `src/models.py` with Pydantic models
- [ ] Create `src/events.py` with event emitter
- [ ] Create `src/workspace.py` with session storage
- [ ] Create `src/audio_player.py` with multiprocessing playback
- [ ] Create `src/button_handler.py` with MQTT client
- [ ] Create `src/session_manager.py` with state machine
- [ ] Create `src/server.py` with FastAPI endpoints (stub)
- [ ] Create `src/main.py` to wire everything
- [ ] Create `requirements.txt`
- [ ] Add comprehensive logging
- [ ] Write unit tests

---

## Testing

```bash
# Run server
python -m src.main

# Simulate button press (requires MQTT broker)
mosquitto_pub -h localhost -t "button-coder/button_1" -m '{"action":"on"}'

# Check session folder
ls workspace/
```