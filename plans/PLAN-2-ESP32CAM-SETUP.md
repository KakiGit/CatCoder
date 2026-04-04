# Feature: ESP32-CAM Setup Scripts

**Priority:** High  
**Dependencies:** None  
**Estimated Effort:** Medium

---

## Overview

Scripts and firmware for flashing ESP32-CAM board with WiFi streaming capability for continuous video monitoring.

---

## File Structure

```
button-coder/
└── esp32cam/
    ├── firmware/
    │   └── CameraWebServer/
    │       ├── CameraWebServer.ino
    │       ├── camera_pins.h
    │       └── camera_index.h
    ├── flash.sh              # Flash script (bash)
    ├── flash.py              # Flash script (Python alternative)
    ├── configure.py          # Post-flash WiFi config
    ├── monitor.py            # Test/monitor streaming
    └── README.md
```

---

## Hardware Requirements

- ESP32-CAM module
- FTDI programmer (USB-TTL) or ESP32-CAM-MB board
- 5V power supply
- WiFi network

---

## Firmware Features

Based on ESP32 CameraWebServer example with modifications:

1. **Continuous MJPEG streaming** on port 81
2. **Snapshot endpoint** at `/capture`
3. **WiFi configuration** via serial or captive portal
4. **Status LED** indicator
5. **OTA update support** (optional)

### Camera Settings

```cpp
// Recommended settings for button-coder use case
config.frame_size = FRAMESIZE_VGA;      // 640x480, good balance
config.jpeg_quality = 12;                // 1-63, lower = higher quality
config.fb_count = 2;                     // Frame buffer count
```

### Stream Endpoint

```
GET /stream     → MJPEG stream (multipart/x-mixed-replace)
GET /capture    → Single JPEG snapshot
GET /status     → JSON status
```

---

## flash.sh Script

```bash
#!/bin/bash
set -e

# Configuration
BOARD="esp32cam"
FQBN="esp32:esp32:esp32cam"
SKETCH="firmware/CameraWebServer"
BAUD=921600

# Detect port
PORT=$(ls /dev/ttyUSB* /dev/ttyACM* 2>/dev/null | head -1)
if [ -z "$PORT" ]; then
    echo "No ESP32 device found"
    exit 1
fi

echo "Found device at $PORT"

# Check if Arduino CLI is installed
if ! command -v arduino-cli &> /dev/null; then
    echo "Installing Arduino CLI..."
    curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | sh
fi

# Install ESP32 board
arduino-cli core update-index
arduino-cli core install esp32:esp32

# Compile and upload
echo "Compiling..."
arduino-cli compile --fqbn $FQBN $SKETCH

echo "Uploading..."
arduino-cli upload -p $PORT --fqbn $FQBN $SKETCH

echo "Done! Opening serial monitor..."
python configure.py --port $PORT
```

---

## configure.py Script

Handles WiFi configuration after flashing:

```python
#!/usr/bin/env python3
"""
Configure ESP32-CAM WiFi settings via serial.

Usage:
    python configure.py --port /dev/ttyUSB0 --ssid MyWiFi --password secret
    python configure.py --port /dev/ttyUSB0 --interactive
"""

import argparse
import serial
import time
import json

BAUD_RATE = 115200
TIMEOUT = 5

def configure_wifi(port: str, ssid: str, password: str, static_ip: str = None):
    ser = serial.Serial(port, BAUD_RATE, timeout=TIMEOUT)
    time.sleep(2)  # Wait for ESP32 to be ready
    
    # Send configuration command
    config = {
        "ssid": ssid,
        "password": password,
    }
    if static_ip:
        config["ip"] = static_ip
    
    ser.write(b"CONFIG:" + json.dumps(config).encode() + b"\n")
    
    # Wait for response
    response = ser.read_until(b"OK").decode()
    if "OK" not in response:
        raise RuntimeError(f"Configuration failed: {response}")
    
    # Get assigned IP
    ser.write(b"GET_IP\n")
    ip = ser.read_until(b"\n").decode().strip()
    
    ser.close()
    return ip

def interactive_mode(port: str):
    ssid = input("WiFi SSID: ")
    password = input("WiFi Password: ")
    static_ip = input("Static IP (leave empty for DHCP): ") or None
    
    ip = configure_wifi(port, ssid, password, static_ip)
    print(f"ESP32-CAM configured! IP: {ip}")
    print(f"Stream URL: http://{ip}:81/stream")
    print(f"Snapshot URL: http://{ip}/capture")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", required=True)
    parser.add_argument("--ssid")
    parser.add_argument("--password")
    parser.add_argument("--static-ip")
    parser.add_argument("--interactive", action="store_true")
    args = parser.parse_args()
    
    if args.interactive:
        interactive_mode(args.port)
    else:
        ip = configure_wifi(args.port, args.ssid, args.password, args.static_ip)
        print(f"Configured! IP: {ip}")
```

---

## monitor.py Script

Test the stream after configuration:

```python
#!/usr/bin/env python3
"""
Monitor ESP32-CAM stream and test connectivity.
"""

import cv2
import requests
import time

def test_stream(url: str, duration: int = 10):
    """Test MJPEG stream for N seconds."""
    print(f"Testing stream: {url}")
    cap = cv2.VideoCapture(url)
    
    if not cap.isOpened():
        raise RuntimeError("Cannot open stream")
    
    start = time.time()
    frame_count = 0
    
    while time.time() - start < duration:
        ret, frame = cap.read()
        if ret:
            frame_count += 1
            cv2.imshow("ESP32-CAM", frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
    
    cap.release()
    cv2.destroyAllWindows()
    
    fps = frame_count / duration
    print(f"Stream OK: {frame_count} frames in {duration}s ({fps:.1f} fps)")

def test_snapshot(url: str):
    """Test snapshot endpoint."""
    print(f"Testing snapshot: {url}")
    resp = requests.get(url, timeout=5)
    if resp.status_code == 200:
        print(f"Snapshot OK: {len(resp.content)} bytes")
    else:
        raise RuntimeError(f"Snapshot failed: {resp.status_code}")

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--stream", default="http://192.168.1.100:81/stream")
    parser.add_argument("--snapshot", default="http://192.168.1.100/capture")
    parser.add_argument("--duration", type=int, default=10)
    args = parser.parse_args()
    
    test_snapshot(args.snapshot)
    test_stream(args.stream, args.duration)
```

---

## Firmware Code (CameraWebServer.ino)

Based on ESP32 CameraWebServer example, modified for auto-stream:

```cpp
#include "esp_camera.h"
#include "camera_pins.h"
#include <WiFi.h>

const char* ssid = "YOUR_SSID";
const char* password = "YOUR_PASSWORD";

void startCameraServer();

void setup() {
    Serial.begin(115200);
    Serial.setDebugOutput(true);
    
    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sscb_sda = SIOD_GPIO_NUM;
    config.pin_sscb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.frame_size = FRAMESIZE_VGA;
    config.pixel_format = PIXFORMAT_JPEG;
    config.grab_mode = CAMERA_GRAB_LATEST;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.jpeg_quality = 12;
    config.fb_count = 2;
    
    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("Camera init failed: 0x%x", err);
        return;
    }
    
    WiFi.begin(ssid, password);
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("");
    Serial.println("WiFi connected");
    
    startCameraServer();
    
    Serial.print("Camera Ready! Use 'http://");
    Serial.print(WiFi.localIP());
    Serial.println("' to connect");
}

void loop() {
    delay(10000);
}
```

---

## Tasks

- [ ] Create `esp32cam/` directory structure
- [ ] Create `CameraWebServer.ino` with auto-stream
- [ ] Create `camera_pins.h` with ESP32-CAM pin definitions
- [ ] Create `flash.sh` with auto-detection
- [ ] Create `configure.py` for WiFi setup
- [ ] Create `monitor.py` for testing
- [ ] Write `README.md` with setup instructions
- [ ] Test on actual ESP32-CAM hardware
- [ ] Add fallback WiFi configuration (SmartConfig or AP mode)

---

## Wiring Diagram

```
ESP32-CAM    FTDI Programmer
----------   --------------
5V      →    VCC
GND     →    GND
U0R     →    TX
U0T     →    RX
IO0     →    GND (for flashing only)
```

---

## Notes

- For flashing, GPIO0 must be connected to GND
- After flashing, disconnect GPIO0 from GND and reset
- Use external 5V power supply for stable streaming
- Default stream port is 81 (not 80)
- Consider adding authentication for production use