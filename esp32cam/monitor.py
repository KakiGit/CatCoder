#!/usr/bin/env python3
"""
Monitor ESP32-CAM stream and test connectivity.

Usage:
    python monitor.py --ip 192.168.1.100
    python monitor.py --stream http://192.168.1.100:81/stream --snapshot http://192.168.1.100:81/capture
    python monitor.py --ip 192.168.1.100 --test-only
"""

import argparse
import sys
import time
import json
from typing import Optional
from urllib.parse import urlparse

try:
    import requests
except ImportError:
    print("requests required. Install with: pip install requests")
    sys.exit(1)


def test_connection(url: str, timeout: int = 5) -> bool:
    """Test basic HTTP connection to endpoint."""
    try:
        response = requests.head(url, timeout=timeout)
        return response.status_code < 500
    except requests.RequestException:
        return False


def test_status(base_url: str, timeout: int = 5) -> dict:
    """Test /status endpoint and return JSON data."""
    url = f"{base_url}/status"
    print(f"Testing status: {url}")

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        data = response.json()
        print(f"  Status OK: {json.dumps(data, indent=2)}")
        return data
    except requests.RequestException as e:
        print(f"  Status FAILED: {e}")
        return {}
    except json.JSONDecodeError as e:
        print(f"  Status FAILED (invalid JSON): {e}")
        return {}


def test_snapshot(url: str, timeout: int = 10, save_file: Optional[str] = None) -> bool:
    """Test snapshot endpoint and optionally save image."""
    print(f"Testing snapshot: {url}")

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()

        content_type = response.headers.get("Content-Type", "")
        if "image" not in content_type and "jpeg" not in content_type:
            print(f"  Warning: Unexpected content type: {content_type}")

        content_length = len(response.content)
        print(f"  Snapshot OK: {content_length} bytes")

        if save_file:
            with open(save_file, "wb") as f:
                f.write(response.content)
            print(f"  Saved to: {save_file}")

        if content_length < 100:
            print(f"  Warning: Very small image ({content_length} bytes)")
            return False

        return True

    except requests.RequestException as e:
        print(f"  Snapshot FAILED: {e}")
        return False


def test_stream(url: str, duration: int = 10, display: bool = True) -> dict:
    """Test MJPEG stream for N seconds and return statistics."""
    print(f"Testing stream: {url} (duration: {duration}s)")

    try:
        import cv2
    except ImportError:
        print("  OpenCV not available, using requests for stream test")
        return test_stream_http(url, duration)

    cap = cv2.VideoCapture(url)

    if not cap.isOpened():
        print("  Stream FAILED: Cannot open stream")
        return {"success": False, "error": "Cannot open stream"}

    start = time.time()
    frame_count = 0
    last_fps_time = start
    fps_samples = []
    errors = 0

    print("  Streaming... (press 'q' to stop)")

    while (time.time() - start) < duration:
        ret, frame = cap.read()

        if not ret:
            errors += 1
            time.sleep(0.1)
            continue

        frame_count += 1
        current_time = time.time()

        if frame_count % 10 == 0:
            fps = 10 / (current_time - last_fps_time)
            fps_samples.append(fps)
            last_fps_time = current_time
            print(f"    Frames: {frame_count}, FPS: {fps:.1f}", end="\r")

        if display:
            cv2.imshow("ESP32-CAM", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                print("\n  Stream stopped by user")
                break

    cap.release()
    if display:
        cv2.destroyAllWindows()

    elapsed = time.time() - start
    avg_fps = (
        sum(fps_samples) / len(fps_samples) if fps_samples else frame_count / elapsed
    )

    print(
        f"\n  Stream OK: {frame_count} frames in {elapsed:.1f}s ({avg_fps:.1f} fps avg)"
    )

    if errors > 0:
        print(f"  Warning: {errors} read errors encountered")

    return {
        "success": True,
        "frames": frame_count,
        "duration": elapsed,
        "fps": avg_fps,
        "errors": errors,
    }


def test_stream_http(url: str, duration: int = 10) -> dict:
    """Test stream using HTTP requests (fallback without OpenCV)."""
    print("  Using HTTP stream test (no display)")

    try:
        response = requests.get(url, stream=True, timeout=duration + 5)
        response.raise_for_status()
    except requests.RequestException as e:
        print(f"  Stream FAILED: {e}")
        return {"success": False, "error": str(e)}

    content_type = response.headers.get("Content-Type", "")
    if "multipart" not in content_type:
        print(f"  Warning: Not multipart stream: {content_type}")

    start = time.time()
    frame_count = 0
    boundary = (
        b"--" + content_type.split("boundary=")[-1].encode()
        if "boundary=" in content_type
        else b"--123456789000000000000987654321"
    )

    buffer = b""
    while (time.time() - start) < duration:
        try:
            chunk = response.raw.read(8192)
            if not chunk:
                break
            buffer += chunk
            frame_count += buffer.count(b"Content-Type: image/jpeg")
            buffer = buffer[-65536:]
        except Exception as e:
            print(f"  Read error: {e}")
            break

    elapsed = time.time() - start
    fps = frame_count / elapsed if elapsed > 0 else 0

    print(f"  Stream OK: ~{frame_count} frames in {elapsed:.1f}s (~{fps:.1f} fps)")

    response.close()

    return {"success": True, "frames": frame_count, "duration": elapsed, "fps": fps}


def test_stream_rtsp(url: str, duration: int = 10) -> dict:
    """Test RTSP stream if available."""
    print(f"Testing RTSP stream: {url}")
    return test_stream(url, duration)


def benchmark_stream(url: str, iterations: int = 100) -> dict:
    """Benchmark stream performance with multiple snapshot requests."""
    print(f"Benchmarking snapshot endpoint: {url}")

    times = []
    sizes = []
    errors = 0

    for i in range(iterations):
        start = time.time()
        try:
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            elapsed = time.time() - start
            times.append(elapsed)
            sizes.append(len(response.content))
            if (i + 1) % 10 == 0:
                print(f"  Progress: {i + 1}/{iterations}", end="\r")
        except requests.RequestException:
            errors += 1

    print()

    if not times:
        return {"success": False, "errors": errors}

    avg_time = sum(times) / len(times)
    min_time = min(times)
    max_time = max(times)
    avg_size = sum(sizes) / len(sizes)

    print(f"  Benchmark complete:")
    print(f"    Requests: {len(times)}/{iterations}")
    print(f"    Avg time: {avg_time * 1000:.1f}ms")
    print(f"    Min time: {min_time * 1000:.1f}ms")
    print(f"    Max time: {max_time * 1000:.1f}ms")
    print(f"    Avg size: {avg_size:.0f} bytes")
    print(f"    Errors: {errors}")

    return {
        "success": True,
        "requests": len(times),
        "avg_time_ms": avg_time * 1000,
        "min_time_ms": min_time * 1000,
        "max_time_ms": max_time * 1000,
        "avg_size_bytes": avg_size,
        "errors": errors,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Monitor ESP32-CAM stream and test connectivity",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --ip 192.168.1.100
  %(prog)s --stream http://192.168.1.100:81/stream --duration 30
  %(prog)s --ip 192.168.1.100 --test-only
  %(prog)s --ip 192.168.1.100 --benchmark 100
        """,
    )
    parser.add_argument("--ip", help="ESP32-CAM IP address")
    parser.add_argument(
        "--port", type=int, default=81, help="Stream port (default: 81)"
    )
    parser.add_argument("--stream", help="Full stream URL")
    parser.add_argument("--snapshot", help="Full snapshot URL")
    parser.add_argument(
        "--duration", "-d", type=int, default=10, help="Test duration in seconds"
    )
    parser.add_argument(
        "--test-only", action="store_true", help="Only test connectivity, no display"
    )
    parser.add_argument(
        "--no-display", action="store_true", help="Don't display video window"
    )
    parser.add_argument("--save-snapshot", help="Save snapshot to file")
    parser.add_argument(
        "--benchmark", "-b", type=int, help="Run benchmark with N iterations"
    )

    args = parser.parse_args()

    if not args.ip and not args.stream and not args.snapshot:
        parser.error("Either --ip, --stream, or --snapshot is required")

    base_url = f"http://{args.ip}:{args.port}" if args.ip else None
    stream_url = args.stream or (f"{base_url}/stream" if base_url else None)
    snapshot_url = args.snapshot or (f"{base_url}/capture" if base_url else None)

    print("ESP32-CAM Monitor")
    print("=" * 50)

    results = {}

    if base_url:
        print(f"\nBase URL: {base_url}")
        results["status"] = test_status(base_url)

    if snapshot_url:
        print()
        results["snapshot"] = test_snapshot(snapshot_url, save_file=args.save_snapshot)

    if stream_url and not args.test_only:
        print()
        results["stream"] = test_stream(
            stream_url, duration=args.duration, display=not args.no_display
        )

    if args.benchmark and snapshot_url:
        print()
        results["benchmark"] = benchmark_stream(snapshot_url, args.benchmark)

    print("\n" + "=" * 50)
    print("Test Summary:")
    for test, result in results.items():
        if isinstance(result, dict):
            status = "PASS" if result.get("success", result) else "FAIL"
        else:
            status = "PASS" if result else "FAIL"
        print(f"  {test}: {status}")

    return (
        0
        if all(
            r if isinstance(r, bool) else r.get("success", True)
            for r in results.values()
        )
        else 1
    )


if __name__ == "__main__":
    sys.exit(main())
