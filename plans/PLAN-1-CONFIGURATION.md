# Feature: Configuration System

**Priority:** High (Required by most other features)  
**Dependencies:** None  
**Estimated Effort:** Small

---

## Overview

TOML-based configuration file for server settings, MQTT connection, ESP32-CAM connection, audio files, and opencode settings.

---

## File Structure

```
button-coder/
├── config.toml              # Main config file
├── config.example.toml      # Example config for reference
└── src/
    └── config.py            # Config loader with Pydantic models
```

---

## config.toml Schema

```toml
[server]
host = "0.0.0.0"
port = 8080
workspace = "./workspace"              # Where sessions are stored

[mqtt]
host = "127.0.0.1"
port = 1883
topic_prefix = "button-coder"
keepalive = 60

[esp32cam]
stream_url = "http://192.168.1.100:81/stream"
snapshot_url = "http://192.168.1.100/capture"
pre_buffer_seconds = 10
reconnect_delay = 5

[audio]
directory = "./audio"
default_sound = "default.mp3"

[buttons]
# Map button IDs to meanings
# Each button can have multiple actions (on, off, brightness_up, brightness_down)
[buttons.button_1]
meaning = "add_element"
audio = "click.mp3"
[buttons.button_2]
meaning = "remove_element"
audio = "delete.mp3"
[buttons.button_3]
meaning = "change_style"
audio = "style.mp3"
[buttons.button_4]
meaning = "confirm"
audio = "confirm.mp3"

[opencode]
api_url = "http://localhost:3000"
max_concurrent_sessions = 1        # Queue processing (serial)
timeout = 120                      # Seconds per prompt
retry_attempts = 3

[session]
timeout_seconds = 30               # End session after 30s of no button presses
date_format = "%Y%m%d%H%M%S"
max_sessions = 100                  # Cleanup old sessions

[remotion]
output_dir = "./remotion-videos"
fps = 30
resolution = [1920, 1080]

[webpage_recorder]
interval = 1                       # Screenshot interval in seconds
output_format = "png"
```

---

## config.py Implementation

### Dependencies
```
tomli>=2.0.0        # For Python < 3.11
pydantic>=2.0.0
python-dotenv>=1.0.0
```

### Key Classes

```python
from pydantic import BaseModel
from typing import Optional

class ServerConfig(BaseModel):
    host: str = "0.0.0.0"
    port: int = 8080
    workspace: str = "./workspace"

class MQTTConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 1883
    topic_prefix: str = "button-coder"
    keepalive: int = 60

class ESP32CamConfig(BaseModel):
    stream_url: str
    snapshot_url: str
    pre_buffer_seconds: int = 10
    reconnect_delay: int = 5

class AudioConfig(BaseModel):
    directory: str = "./audio"
    default_sound: str = "default.mp3"

class ButtonConfig(BaseModel):
    meaning: str
    audio: str

class OpencodeConfig(BaseModel):
    api_url: str = "http://localhost:3000"
    max_concurrent_sessions: int = 1
    timeout: int = 120
    retry_attempts: int = 3

class SessionConfig(BaseModel):
    timeout_seconds: int = 30
    date_format: str = "%Y%m%d%H%M%S"
    max_sessions: int = 100

class RemotionConfig(BaseModel):
    output_dir: str = "./remotion-videos"
    fps: int = 30
    resolution: tuple[int, int] = (1920, 1080)

class WebpageRecorderConfig(BaseModel):
    interval: int = 1
    output_format: str = "png"

class Config(BaseModel):
    server: ServerConfig
    mqtt: MQTTConfig
    esp32cam: ESP32CamConfig
    audio: AudioConfig
    buttons: dict[str, ButtonConfig]
    opencode: OpencodeConfig
    session: SessionConfig
    remotion: RemotionConfig
    webpage_recorder: WebpageRecorderConfig
```

### Loading Logic

1. Load TOML file using `tomli.load()` or `tomllib.load()` (3.11+)
2. Override with environment variables matching pattern `BUTTON_CODER_<SECTION>_<KEY>`
3. Validate with Pydantic
4. Expand `~` in paths
5. Ensure required directories exist

### Singleton Access

```python
_config: Optional[Config] = None

def get_config() -> Config:
    global _config
    if _config is None:
        _config = load_config()
    return _config
```

---

## Tasks

- [ ] Create `config.example.toml` with documented options
- [ ] Create `src/config.py` with Pydantic models
- [ ] Implement `load_config()` function
- [ ] Add environment variable override support
- [ ] Add path expansion for `~` and environment variables
- [ ] Create config directory if missing
- [ ] Add `get_config()` singleton accessor
- [ ] Write unit tests for config loading

---

## Testing

```bash
# Test config loading
python -c "from src.config import get_config; print(get_config())"

# Test environment override
BUTTON_CODER_SERVER_PORT=9000 python -c "from src.config import get_config; print(get_config().server.port)"
```

---

## Notes

- Config file should be gitignored, only `config.example.toml` committed
- Validate audio files exist at startup
- Validate ESP32-CAM URLs are reachable (optional, can fail gracefully)