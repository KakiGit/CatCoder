#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKETCH="$SCRIPT_DIR/firmware/CameraWebServer"
FQBN="esp32:esp32:esp32cam"
BAUD=921600

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info() { echo -e "${GREEN}[INFO]${NC} $1"; }
warn() { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; exit 1; }

detect_port() {
    local port=""
    
    for p in /dev/ttyUSB* /dev/ttyACM*; do
        if [ -e "$p" ]; then
            if [ -z "$port" ]; then
                port="$p"
            fi
        fi
    done 2>/dev/null
    
    if [ -z "$port" ]; then
        error "No ESP32 device found. Please connect your ESP32-CAM and try again."
    fi
    
    echo "$port"
}

check_arduino_cli() {
    if ! command -v arduino-cli &> /dev/null; then
        info "Arduino CLI not found. Installing..."
        curl -fsSL https://raw.githubusercontent.com/arduino/arduino-cli/master/install.sh | sh
        export PATH="$HOME/bin:$PATH"
    fi
}

install_esp32_core() {
    info "Updating Arduino core index..."
    arduino-cli core update-index
    
    if ! arduino-cli core list | grep -q "esp32:esp32"; then
        info "Installing ESP32 core..."
        arduino-cli core install esp32:esp32
    else
        info "ESP32 core already installed"
    fi
}

compile_firmware() {
    info "Compiling firmware..."
    arduino-cli compile --fqbn "$FQBN" "$SKETCH" --warnings all
    info "Compilation successful!"
}

upload_firmware() {
    local port="$1"
    info "Uploading to $port..."
    info "Make sure GPIO0 is connected to GND for flashing mode!"
    sleep 2
    
    if arduino-cli upload -p "$port" --fqbn "$FQBN" "$SKETCH" --upload-property upload.speed="$BAUD"; then
        info "Upload successful!"
    else
        error "Upload failed. Check connections and try again."
    fi
}

open_monitor() {
    local port="$1"
    info "Opening serial monitor on $port..."
    info "Press Ctrl+C to exit"
    info "Disconnect GPIO0 from GND and press RESET on the ESP32-CAM"
    sleep 1
    python3 "$SCRIPT_DIR/configure.py" --port "$port" --interactive
}

main() {
    info "ESP32-CAM Flash Tool"
    echo "================================"
    
    PORT=$(detect_port)
    info "Found device at $PORT"
    
    check_arduino_cli
    install_esp32_core
    compile_firmware
    upload_firmware "$PORT"
    
    echo ""
    info "Flashing complete!"
    info "Disconnect GPIO0 from GND and press the RESET button"
    echo ""
    
    read -p "Open configuration tool? [Y/n] " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Nn]$ ]]; then
        open_monitor "$PORT"
    fi
}

main "$@"