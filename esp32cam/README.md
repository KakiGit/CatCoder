# ESP32-CAM Setup for Button Coder

Scripts and firmware for flashing ESP32-CAM board with WiFi streaming capability for continuous video monitoring.

## Hardware Requirements

- ESP32-CAM module
- FTDI programmer (USB-TTL) or ESP32-CAM-MB board
- 5V power supply (recommended for stable streaming)
- WiFi network

## Quick Start

### 1. Flash Firmware

```bash
cd esp32cam
./flash.sh
```

The script will:
- Auto-detect connected ESP32-CAM
- Install Arduino CLI if needed
- Install ESP32 board support
- Compile and upload firmware

**Important:** Connect GPIO0 to GND before flashing, then disconnect and press RESET.

### 2. Configure WiFi

Interactive mode:
```bash
python configure.py --port /dev/ttyUSB0 --interactive
```

Command-line mode:
```bash
python configure.py --port /dev/ttyUSB0 --ssid MyWiFi --password secret
```

Scan for ports:
```bash
python configure.py --scan
```

### 3. Test Stream

Test both stream and snapshot:
```bash
python monitor.py --ip 192.168.1.100
```

Test snapshot only:
```bash
python monitor.py --ip 192.168.1.100 --test-only
```

Run performance benchmark:
```bash
python monitor.py --ip 192.168.1.100 --benchmark 100
```

## Wiring Diagram

For flashing with FTDI programmer:

```
ESP32-CAM    FTDI Programmer
----------   --------------
5V      →    VCC
GND     →    GND
U0R     →    TX
U0T     →    RX
IO0     →    GND (for flashing only)
```

**Note:** Disconnect IO0 from GND after flashing and press RESET.

## Endpoints

| Endpoint | Port | Description |
|----------|------|-------------|
| `/` | 81 | Web interface |
| `/stream` | 81 | MJPEG stream |
| `/capture` | 81 | Single JPEG snapshot |
| `/status` | 81 | JSON status |

### Example URLs

```
Stream:    http://192.168.1.100:81/stream
Snapshot:  http://192.168.1.100:81/capture
Status:    http://192.168.1.100:81/status
```

## Camera Settings

Default configuration (optimized for video monitoring):

```cpp
config.frame_size = FRAMESIZE_VGA;  // 640x480
config.jpeg_quality = 12;           // Quality (1-63, lower = better)
config.fb_count = 2;                // Frame buffers
config.grab_mode = CAMERA_GRAB_LATEST;
```

## File Structure

```
esp32cam/
├── firmware/
│   └── CameraWebServer/
│       ├── CameraWebServer.ino  # Main firmware
│       ├── camera_pins.h         # Pin definitions
│       └── camera_index.h        # Web interface HTML
├── flash.sh          # Flash script (bash)
├── configure.py      # WiFi configuration tool
├── monitor.py        # Stream testing tool
└── README.md
```

## Troubleshooting

### Camera init failed
- Check camera ribbon cable connection
- Ensure camera module is properly seated
- Try different camera module

### WiFi not connecting
- Check SSID and password
- Ensure router is 2.4GHz (ESP32 doesn't support 5GHz)
- Try moving closer to router

### Brownout detector triggered
- Use external 5V power supply
- Add capacitor across power pins
- Reduce `fb_count` to 1 in firmware

### Stream is slow/laggy
- Reduce `framesize` in firmware (try `FRAMESIZE_QVGA`)
- Increase `jpeg_quality` (try 15-20)
- Check WiFi signal strength

## Requirements

- Python 3.8+
- pyserial: `pip install pyserial`
- requests: `pip install requests`
- OpenCV (optional, for display): `pip install opencv-python`

## License

Part of the button-coder project.