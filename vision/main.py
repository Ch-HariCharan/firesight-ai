"""
FireSight-AI: Vision Node Main Service
Reads live video stream, processes AI inference, manages the 10-second rolling DVR buffer,
hosts the local MJPEG stream, and dispatches alert webhooks to the API Backend.
"""

import argparse
import os
import sys
import time
import cv2
import numpy as np

# Ensure root workspace is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from vision.config import (
    CAMERA_INDEX,
    FRAME_WIDTH,
    FRAME_HEIGHT,
    STREAM_HOST,
    STREAM_PORT,
    BACKEND_HOST,
    ALERT_WEBHOOK_URL,
    DEFAULT_BASE_MODEL,
    DEFAULT_CUSTOM_MODEL,
)
from vision.detector import FireSightVisionDetector
from vision.dvr import PreRollDVR
from vision.alert_client import AlertClient
from vision.streamer import broadcaster, start_streaming_server


def open_camera(source: str, width: int = FRAME_WIDTH, height: int = FRAME_HEIGHT):
    """Opens video capture device with Windows DirectShow support or fallback."""
    if source.lower() == "mock":
        print("[VisionNode] Starting synthetic simulation test stream...")
        try:
            from mock_camera import MockCameraStream
            return MockCameraStream(width=width, height=height)
        except ImportError:
            pass

    # Integer device index
    try:
        cam_idx = int(source)
        is_index = True
    except ValueError:
        cam_idx = source
        is_index = False

    if is_index:
        print(f"[VisionNode] Connecting to Camera Device [{cam_idx}]...")
        if sys.platform.startswith("win"):
            cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW)
            if not cap.isOpened():
                cap = cv2.VideoCapture(cam_idx)
        else:
            cap = cv2.VideoCapture(cam_idx)

        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            return cap
    else:
        # File or RTSP
        print(f"[VisionNode] Connecting to video source: {cam_idx}...")
        cap = cv2.VideoCapture(cam_idx)
        if cap.isOpened():
            return cap

    return None


def main():
    parser = argparse.ArgumentParser(description="FireSight-AI: Vision Node")
    parser.add_argument(
        "--camera",
        type=str,
        default=CAMERA_INDEX,
        help="Camera device index (0, 1), video file, or 'mock'",
    )
    parser.add_argument(
        "--backend-url",
        type=str,
        default=ALERT_WEBHOOK_URL,
        help=f"FastAPI Backend alert webhook URL (default: {ALERT_WEBHOOK_URL})",
    )
    parser.add_argument(
        "--stream-port",
        type=int,
        default=STREAM_PORT,
        help=f"Local MJPEG streaming port (default: {STREAM_PORT})",
    )
    parser.add_argument(
        "--no-demo",
        action="store_true",
        help="Disable color-heuristic Demo Flame fallback",
    )
    parser.add_argument(
        "--headless",
        action="store_true",
        help="Run without displaying OpenCV GUI desktop window",
    )
    args = parser.parse_args()

    print("=" * 65)
    print("      FIRESIGHT-AI | TIER 1: AUTONOMOUS VISION NODE")
    print("=" * 65)

    # 1. Initialize Subsystems
    detector = FireSightVisionDetector(
        base_model_path=str(DEFAULT_BASE_MODEL),
        custom_weights_path=str(DEFAULT_CUSTOM_MODEL),
        enable_demo=not args.no_demo,
    )
    dvr = PreRollDVR(maxlen=300)
    alert_client = AlertClient(webhook_url=args.backend_url)

    # 2. Start Local MJPEG Streaming Server
    start_streaming_server(host=STREAM_HOST, port=args.stream_port)

    # 3. Connect to Camera
    cap = open_camera(args.camera)
    if cap is None or not cap.isOpened():
        print(f"[VisionNode] ERROR: Unable to access camera device '{args.camera}'.")
        print("Tip: If running without a webcam, test with: python -m vision.main --camera mock")
        sys.exit(1)

    window_name = "FireSight-AI : Vision Node Live Feed"
    if not args.headless:
        cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window_name, 960, 540)

    print("\n[VisionNode] Live inference loop active.")
    print(f"  -> Local MJPEG Stream: http://localhost:{args.stream_port}/stream")
    print(f"  -> Alert Webhook Target: {args.backend_url}")
    print("  -> Pre-Roll DVR: 300 Frames rolling circular buffer (10s)")
    if not args.headless:
        print("  -> Press [Q] or [ESC] on desktop window to exit.\n")

    frame_counter = 0
    fps_smooth = 30.0
    prev_time = time.time()

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                time.sleep(0.01)
                continue

            frame_counter += 1
            now = time.time()
            dt = now - prev_time
            prev_time = now
            if dt > 0:
                fps_smooth = (0.85 * fps_smooth) + (0.15 * (1.0 / dt))

            # A. Append raw frame into 10-second Pre-Roll DVR buffer
            dvr.append(frame)

            # B. Run Deep Learning & Heuristic Detection Pipeline
            detections, person_count, is_fire, max_fire_conf, annotated = detector.process_frame(frame)

            # Overlay FPS onto top right
            cv2.putText(
                annotated,
                f"{fps_smooth:.1f} FPS",
                (annotated.shape[1] - 80, 26),
                cv2.FONT_HERSHEY_DUPLEX,
                0.45,
                (0, 215, 255),
                1,
                cv2.LINE_AA,
            )

            # C. Update MJPEG broadcaster for live stream consumers
            broadcaster.update(annotated)

            # D. Handle Fire Threat Events
            if is_fire:
                # 1. Trigger background Pre-Roll DVR video file export (incident.mp4)
                dvr.trigger_async_save()

                # 2. Dispatch Alert Payload to Cloud Backend
                threat_label = "FIRE_DEMO" if any(d.label == "Fire (Demo)" for d in detections) else "FIRE"
                alert_client.send_alert(
                    frame=annotated,
                    person_count=person_count,
                    threat_type=threat_label,
                    confidence=max_fire_conf,
                )

            # E. Optional Desktop OpenCV Preview
            if not args.headless:
                cv2.imshow(window_name, annotated)
                key = cv2.waitKey(1) & 0xFF
                if key in (ord("q"), ord("Q"), 27):
                    print("[VisionNode] User requested termination.")
                    break
                elif key in (ord("s"), ord("S")):
                    clip = dvr.save_incident_clip(prefix="manual_clip")
                    print(f"[VisionNode] Manual DVR clip exported: {clip}")

    except KeyboardInterrupt:
        print("\n[VisionNode] Stopping vision node...")
    finally:
        cap.release()
        if not args.headless:
            cv2.destroyAllWindows()
        print("[VisionNode] Vision node stopped safely.")


if __name__ == "__main__":
    main()
