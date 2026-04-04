#!/usr/bin/env python3
"""
Configure ESP32-CAM WiFi settings via serial connection.

Usage:
    python configure.py --port /dev/ttyUSB0 --ssid MyWiFi --password secret
    python configure.py --port /dev/ttyUSB0 --interactive
    python configure.py --port /dev/ttyUSB0 --scan
"""

import argparse
import sys
import time
from typing import Optional

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print("pyserial required. Install with: pip install pyserial")
    sys.exit(1)

BAUD_RATE = 115200
TIMEOUT = 5
CONNECT_TIMEOUT = 30


def scan_ports() -> list:
    """Scan for available serial ports."""
    ports = list_ports.comports()
    if not ports:
        return []
    return [(port.device, port.description) for port in ports]


def open_serial(port: str) -> serial.Serial:
    """Open serial connection to ESP32."""
    try:
        ser = serial.Serial(port, BAUD_RATE, timeout=TIMEOUT)
        time.sleep(2)
        ser.reset_input_buffer()
        ser.reset_output_buffer()
        return ser
    except serial.SerialException as e:
        raise RuntimeError(f"Failed to open {port}: {e}")


def send_command(
    ser: serial.Serial, cmd: str, wait_for: str = None, timeout: float = 10
) -> str:
    """Send command and read response."""
    ser.write((cmd + "\n").encode())
    ser.flush()

    response = ""
    start = time.time()

    while time.time() - start < timeout:
        if ser.in_waiting:
            line = ser.readline().decode("utf-8", errors="ignore").strip()
            response += line + "\n"
            if wait_for and wait_for in line:
                break
        time.sleep(0.1)

    return response


def wait_for_wifi(
    ser: serial.Serial, timeout: float = CONNECT_TIMEOUT
) -> Optional[str]:
    """Wait for WiFi connection and return IP."""
    start = time.time()

    while time.time() - start < timeout:
        line = ser.readline().decode("utf-8", errors="ignore").strip()
        if line:
            print(f"  {line}")

        if "WiFi connected" in line or "Camera Ready" in line:
            ip_line = ser.readline().decode("utf-8", errors="ignore").strip()
            while ip_line:
                if "http://" in ip_line:
                    import re

                    match = re.search(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", ip_line)
                    if match:
                        return match.group(1)
                ip_line = ser.readline().decode("utf-8", errors="ignore").strip()

        if "AP started" in line:
            return None

    return None


def configure_wifi_via_smartconfig(
    ser: serial.Serial, ssid: str, password: str
) -> bool:
    """Configure WiFi using serial commands."""
    config_cmd = f'CONFIG:{{"ssid":"{ssid}","password":"{password}"}}'
    response = send_command(ser, config_cmd, wait_for="OK", timeout=5)
    return "OK" in response


def get_ip(ser: serial.Serial) -> Optional[str]:
    """Get current IP address from ESP32."""
    response = send_command(ser, "GET_IP", timeout=3)
    for line in response.strip().split("\n"):
        line = line.strip()
        if line and not line.startswith("GET_IP"):
            import re

            match = re.match(r"(\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})", line)
            if match:
                return match.group(1)
    return None


def get_status(ser: serial.Serial) -> dict:
    """Get device status as JSON."""
    response = send_command(ser, "GET_STATUS", timeout=3)
    for line in response.strip().split("\n"):
        line = line.strip()
        if line.startswith("{"):
            import json

            try:
                return json.loads(line)
            except json.JSONDecodeError:
                pass
    return {}


def interactive_mode(port: str):
    """Interactive WiFi configuration."""
    print(f"\nConnecting to ESP32-CAM on {port}...")

    try:
        ser = open_serial(port)
    except RuntimeError as e:
        print(f"Error: {e}")
        return

    print("Waiting for ESP32-CAM to initialize...")
    time.sleep(2)

    ser.write(b"\n")
    time.sleep(0.5)

    initial_output = ""
    while ser.in_waiting:
        initial_output += ser.read(ser.in_waiting).decode("utf-8", errors="ignore")

    if initial_output:
        print(initial_output)

    if "Camera Ready" in initial_output:
        ip = get_ip(ser)
        if ip:
            print(f"\nESP32-CAM already configured!")
            print(f"IP: {ip}")
            print(f"Stream URL: http://{ip}:81/stream")
            print(f"Snapshot URL: http://{ip}:81/capture")
            ser.close()
            return

    print("\nESP32-CAM WiFi Configuration")
    print("=" * 40)

    ssid = input("WiFi SSID: ").strip()
    if not ssid:
        print("SSID is required")
        ser.close()
        return

    password = input("WiFi Password: ").strip()

    static_ip = input("Static IP (leave empty for DHCP): ").strip() or None

    print(f"\nConfiguring WiFi for SSID: {ssid}...")

    if configure_wifi_via_smartconfig(ser, ssid, password):
        print("Configuration sent successfully!")
        print("Waiting for WiFi connection...")

        ip = wait_for_wifi(ser)
        if ip:
            print(f"\nESP32-CAM configured successfully!")
            print(f"IP: {ip}")
            print(f"Stream URL: http://{ip}:81/stream")
            print(f"Snapshot URL: http://{ip}:81/capture")
        else:
            print("\nWiFi connection failed. Check credentials and try again.")
    else:
        print("Configuration failed. The device may not support serial configuration.")
        print("Try using SmartConfig or AP mode instead.")

    ser.close()


def auto_configure(port: str, ssid: str, password: str, static_ip: str = None):
    """Non-interactive WiFi configuration."""
    print(f"Connecting to ESP32-CAM on {port}...")

    ser = open_serial(port)

    print("Waiting for device...")
    time.sleep(2)

    if configure_wifi_via_smartconfig(ser, ssid, password):
        print("Configuration sent. Waiting for connection...")
        ip = wait_for_wifi(ser)

        if ip:
            print(f"Success! IP: {ip}")
            print(f"Stream URL: http://{ip}:81/stream")
            print(f"Snapshot URL: http://{ip}:81/capture")
        else:
            print("Connection failed")
            sys.exit(1)
    else:
        print("Configuration failed")
        sys.exit(1)

    ser.close()


def main():
    parser = argparse.ArgumentParser(
        description="Configure ESP32-CAM WiFi settings",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --port /dev/ttyUSB0 --interactive
  %(prog)s --port /dev/ttyUSB0 --ssid MyWiFi --password secret
  %(prog)s --scan
        """,
    )
    parser.add_argument("--port", "-p", help="Serial port (e.g., /dev/ttyUSB0)")
    parser.add_argument("--ssid", "-s", help="WiFi SSID")
    parser.add_argument("--password", "-w", help="WiFi password")
    parser.add_argument("--static-ip", help="Static IP address (optional)")
    parser.add_argument(
        "--interactive", "-i", action="store_true", help="Interactive mode"
    )
    parser.add_argument("--scan", action="store_true", help="Scan for available ports")
    parser.add_argument(
        "--monitor", "-m", action="store_true", help="Open serial monitor"
    )

    args = parser.parse_args()

    if args.scan:
        ports = scan_ports()
        if not ports:
            print("No serial ports found")
            sys.exit(1)
        print("Available ports:")
        for device, desc in ports:
            print(f"  {device}: {desc}")
        return

    if not args.port:
        ports = scan_ports()
        if len(ports) == 1:
            args.port = ports[0][0]
            print(f"Auto-detected port: {args.port}")
        elif len(ports) > 1:
            print("Multiple ports found. Please specify --port")
            for device, desc in ports:
                print(f"  {device}: {desc}")
            sys.exit(1)
        else:
            print("No serial ports found. Connect ESP32-CAM and try again.")
            sys.exit(1)

    if args.monitor:
        print(f"Opening serial monitor on {args.port} (Ctrl+C to exit)...")
        ser = open_serial(args.port)
        try:
            while True:
                if ser.in_waiting:
                    line = ser.readline().decode("utf-8", errors="ignore")
                    print(line, end="")
        except KeyboardInterrupt:
            print("\nMonitor closed")
        finally:
            ser.close()
        return

    if args.interactive:
        interactive_mode(args.port)
    elif args.ssid and args.password:
        auto_configure(args.port, args.ssid, args.password, args.static_ip)
    else:
        interactive_mode(args.port)


if __name__ == "__main__":
    main()
