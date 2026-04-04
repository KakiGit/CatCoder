# Button Coder

A creative coding system where a "creature" controls web development through physical buttons, with video recording and AI-powered code generation.

## Overview

Button Coder captures interactions through:
- **ESP32-CAM** - Continuous video recording with 10-second pre-buffer
- **Physical Buttons** - MQTT-connected buttons for controlling code changes
- **Opencode Integration** - AI interprets button presses and generates code
- **Webpage Recording** - Screenshots of the evolving webpage
- **Remotion Compositions** - Final video combining all elements

## Architecture

```
+-------------------+     MQTT      +------------------+
|   Physical        | -----------> |   Python Server  |
|   Buttons         |              |                  |
+-------------------+              |  - Session Mgmt  |
                                 |  - Audio Playback|
+-------------------+   HTTP API   |  - Video Recording|
|   ESP32-CAM       | <----------> |  - Opencode Queue|
|   (Video Stream)  |              +------------------+
+-------------------+                       |
                                           | HTTP
+-------------------+              +------------------+
|   Opencode        | <----------> |   Webpage        |
|   (AI Server)     |              |   Recorder       |
+-------------------+              |   (Playwright)   |
                                  +------------------+
                                           |
+-------------------+              +------------------+
|   Frontend        | <----------> |   Remotion       |
|   (Dashboard)     |              |   (Composition)  |
+-------------------+              +------------------+
```

## Quick Start

### 1. Prerequisites

- Python 3.11+
- Node.js 18+
- MQTT broker (Mosquitto recommended)
- ESP32-CAM hardware
- Arduino CLI (for flashing ESP32-CAM)

### 2. Configuration

```bash
# Copy example config
cp config.example.toml config.toml

# Edit with your settings
nano config.toml
```

Key settings to configure:
- `mqtt.host` / `mqtt.port` - Your MQTT broker
- `esp32cam.stream_url` - ESP32-CAM stream URL
- `opencode.api_url` - Opencode server URL

### 3. ESP32-CAM Setup

```bash
cd esp32cam

# Flash the firmware
./flash.sh

# Configure WiFi
python configure.py --port /dev/ttyUSB0 --interactive

# Test the stream
python monitor.py --stream http://<ESP32_IP>:81/stream
```

See [esp32cam/README.md](esp32cam/README.md) for detailed instructions.

### 4. Install Python Dependencies

```bash
pip install -r requirements.txt

# Install Playwright browsers
playwright install chromium
```

### 5. Build Frontend

```bash
cd frontend
npm install
npm run build
cd ..
```

### 6. Build Remotion

```bash
cd remotion
npm install
cd ..
```

### 7. Start MQTT Broker

```bash
# Using Mosquitto
mosquitto

# Or with Docker
docker run -it -p 1883:1883 eclipse-mosquitto
```

### 8. Run the Server

```bash
python -m src.main
```

The dashboard will be available at `http://localhost:8080`

## Development

### Run Frontend Dev Server

```bash
cd frontend
npm run dev
```

Frontend dev server runs at `http://localhost:5173` with API proxy to backend.

### Run Remotion Studio

```bash
cd remotion
npm run studio
```

Opens Remotion preview at `http://localhost:3000`

### Simulate Button Press

```bash
# Requires MQTT broker running
mosquitto_pub -h localhost -t "button-coder/button_1" -m '{"action":"on"}'
```

## Project Structure

```
button-coder/
├── config.toml              # Main config (create from example)
├── config.example.toml      # Example config
├── requirements.txt         # Python dependencies
├── src/
│   ├── main.py              # Entry point
│   ├── config.py            # Config loader
│   ├── models.py            # Data models
│   ├── events.py            # Event emitter
│   ├── workspace.py         # Session storage
│   ├── session_manager.py   # Session lifecycle
│   ├── button_handler.py    # MQTT client
│   ├── audio_player.py      # Audio playback
│   ├── server.py            # FastAPI server
│   ├── video_buffer.py      # Pre-buffer
│   ├── video_recorder.py    # Video recording
│   ├── webpage_recorder.py  # Webpage screenshots
│   ├── opencode_client.py   # Opencode API
│   ├── prompt_queue.py      # Prompt queue
│   └ prompt_builder.py      # Prompt generation
│   └── *_types.py           # Type definitions
├── esp32cam/
│   ├── firmware/            # Arduino firmware
│   ├── flash.sh             # Flash script
│   ├── configure.py         # WiFi config
│   ├── monitor.py           # Stream testing
│   └ README.md              # ESP32-CAM docs
├── frontend/
│   ├── src/                 # React components
│   └ package.json           # Frontend deps
│   └ README.md              # Frontend docs
├── remotion/
│   ├── src/                 # Remotion components
│   ├── render.ts            # Render script
│   ├── package.json         # Remotion deps
│   └ README.md              # Remotion docs
├── audio/                   # Audio files (create)
│   ├── click.mp3
│   ├── delete.mp3
│   ├── style.mp3
│   └── confirm.mp3
└── workspace/               # Session data (created on run)
```

## Session Lifecycle

1. **Idle** - Server buffering video from ESP32-CAM
2. **Button Press** - Session starts, audio plays, prompt queued
3. **Active** - Video recording, webpage screenshots, opencode interactions
4. **Timeout** - No button press for 30 seconds → session ends
5. **Session End** - Save metadata, stop recordings
6. **Remotion Render** - Compose final video (optional)

## Button Meanings

| Button | Meaning | Actions |
|--------|---------|---------|
| button_1 | add_element | on, off, brightness_up, brightness_down |
| button_2 | remove_element | on, off, brightness_up, brightness_down |
| button_3 | change_style | on, off, brightness_up, brightness_down |
| button_4 | confirm | on, off, brightness_up, brightness_down |

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /api/sessions` | List all sessions |
| `GET /api/sessions/{id}` | Get session metadata |
| `GET /api/sessions/{id}/video` | Get session video |
| `GET /api/sessions/{id}/opencode` | Get opencode interactions |
| `GET /api/sessions/{id}/webpage/timeline` | Get webpage timeline |
| `GET /api/sessions/{id}/webpage/frame/{n}` | Get screenshot frame |
| `GET /api/current-session` | Get active session |
| `POST /api/sessions/{id}/end` | End session manually |
| `GET /api/stream` | ESP32-CAM stream proxy |

## Environment Variables

Override config with `BUTTON_CODER_<SECTION>_<KEY>`:

```bash
BUTTON_CODER_SERVER_PORT=9000 python -m src.main
BUTTON_CODER_MQTT_HOST=192.168.1.50 python -m src.main
```

## Troubleshooting

### ESP32-CAM not connecting

```bash
# Check stream URL in config.toml
# Test with monitor.py
python esp32cam/monitor.py --stream http://<IP>:81/stream
```

### MQTT not receiving

```bash
# Check MQTT broker is running
mosquitto_sub -h localhost -t "button-coder/#" -v

# Check topic prefix in config matches
```

### Frontend not loading

```bash
# Rebuild frontend
cd frontend && npm run build

# Check dist folder exists
ls frontend/dist
```

### Video not recording

```bash
# Check opencv is installed
pip install opencv-python

# Check stream URL is accessible
curl http://<ESP32_IP>:81/stream
```

## License

MIT