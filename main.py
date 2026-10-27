"""
FireSight-AI: Real-Time CCTV Surveillance System
Detects Fire, Smoke, and Persons using YOLO11 with instant Flame Heuristic fallback.

Key Controls:
  - [Q] or [ESC] : Safely exit and release camera
  - [S]          : Save alert screenshot to 'alerts/' directory
  - [D]          : Toggle Demo Flame Heuristic fallback on/off
  - [M]          : Toggle audio warning alerts
"""

import argparse
from datetime import datetime
import os
import sys
import time
from pathlib import Path
import cv2

from audio_alert import AudioAlertManager
from config import (
    ALERTS_DIR,
    AUTO_SAVE_COOLDOWN_SECONDS,
    DEFAULT_BASE_MODEL,
    DEFAULT_CAMERA_INDEX,
    DEFAULT_CUSTOM_FIRE_MODEL,
    DEFAULT_FRAME_HEIGHT,
    DEFAULT_FRAME_WIDTH,
    ENABLE_AUDIO_ALERT,
    SNAPSHOT_MESSAGE_DURATION,
    CONFIDENCE_FIRE,
    CONFIDENCE_SMOKE,
)
from detector import FireSightDetector
from hud import HUDOverlay
from mock_camera import MockCameraStream


def parse_arguments() -> argparse.Namespace:
    """Parses command-line arguments."""
    parser = argparse.ArgumentParser(
        description="FireSight-AI: Real-Time CCTV Surveillance for Fire, Smoke, and Person Detection."
    )
    parser.add_argument(
        "--camera",
        type=str,
        default=str(DEFAULT_CAMERA_INDEX),
        help=f"Camera device index (e.g. 0) or path to video file (default: {DEFAULT_CAMERA_INDEX})",
    )
    parser.add_argument(
        "--mock",
        action="store_true",
        help="Run with synthetic simulated CCTV camera stream (useful for testing without a webcam)",
    )
    parser.add_argument(
        "--base-model",
        type=str,
        default=str(DEFAULT_BASE_MODEL),
        help="Path to base YOLO model weights (default: weights/yolo11n.pt)",
    )
    parser.add_argument(
        "--fire-weights",
        type=str,
        default=str(DEFAULT_CUSTOM_FIRE_MODEL),
        help="Path to custom fire & smoke YOLO weights (default: weights/fire_smoke_yolo11.pt)",
    )
    parser.add_argument(
        "--conf",
        type=float,
        default=0.45,
        help="General confidence threshold for person detections (default: 0.45)",
    )
    parser.add_argument(
        "--fire-conf",
        type=float,
        default=CONFIDENCE_FIRE,
        help=f"Confidence threshold for Fire detection (default: {CONFIDENCE_FIRE})",
    )
    parser.add_argument(
        "--smoke-conf",
        type=float,
        default=CONFIDENCE_SMOKE,
        help=f"Confidence threshold for Smoke detection (default: {CONFIDENCE_SMOKE})",
    )
    parser.add_argument(
        "--demo-fire",
        action="store_true",
        help="Enable legacy demo flame heuristic fallback (default: False)",
    )
    parser.add_argument(
        "--no-smoke",
        action="store_true",
        help="Disable smoke detection (focus on Fire & Person only)",
    )
    parser.add_argument(
        "--no-sound",
        action="store_true",
        help="Disable audio warning beeps on alert",
    )
    parser.add_argument(
        "--auto-save",
        action="store_true",
        help="Automatically save screenshots to 'alerts/' when fire or smoke is detected",
    )
    parser.add_argument(
        "--width",
        type=int,
        default=DEFAULT_FRAME_WIDTH,
        help=f"Capture frame width (default: {DEFAULT_FRAME_WIDTH})",
    )
    parser.add_argument(
        "--height",
        type=int,
        default=DEFAULT_FRAME_HEIGHT,
        help=f"Capture frame height (default: {DEFAULT_FRAME_HEIGHT})",
    )
    return parser.parse_args()


def open_video_capture(camera_arg: str, width: int, height: int, use_mock: bool):
    """
    Opens video capture device with Windows DirectShow acceleration and graceful fallback.
    """
    if use_mock:
        print("[FireSight] Starting synthetic mock camera feed...")
        return MockCameraStream(width=width, height=height)

    # Check if input is an integer camera device index or a file path
    try:
        cam_index = int(camera_arg)
        is_device_index = True
    except ValueError:
        cam_index = camera_arg
        is_device_index = False

    if is_device_index:
        # On Windows, try cv2.CAP_DSHOW first for instant webcam startup
        print(f"[FireSight] Connecting to camera device index [{cam_index}]...")
        if sys.platform.startswith("win"):
            cap = cv2.VideoCapture(cam_index, cv2.CAP_DSHOW)
            if not cap.isOpened():
                print("[FireSight] DirectShow backend failed, falling back to default backend...")
                cap = cv2.VideoCapture(cam_index)
        else:
            cap = cv2.VideoCapture(cam_index)

        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            return cap
    else:
        # File stream
        if not os.path.exists(cam_index):
            print(f"[FireSight] Error: Video file not found: {cam_index}")
            return None
        print(f"[FireSight] Opening video file: {cam_index}")
        cap = cv2.VideoCapture(cam_index)
        if cap.isOpened():
            return cap

    return None


def save_alert_frame(frame, prefix: str = "alert") -> str:
    """
    Saves an annotated alert frame to the alerts/ directory.
    Returns the relative path of the saved file.
    """
    ALERTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{prefix}_{timestamp}.jpg"
    filepath = ALERTS_DIR / filename

    # Handle multiple saves in the exact same second
    counter = 1
    while filepath.exists():
        filename = f"{prefix}_{timestamp}_{counter}.jpg"
        filepath = ALERTS_DIR / filename
        counter += 1

    cv2.imwrite(str(filepath), frame)
    rel_path = f"alerts/{filename}"
    print(f"[FireSight] Saved snapshot: {rel_path}")
    return rel_path


def main():
    args = parse_arguments()

    print("=" * 65)
    print("           FIRESIGHT-AI : REAL-TIME SURVEILLANCE")
    print("=" * 65)

    # 1. Initialize Audio Alert Manager
    audio_enabled = ENABLE_AUDIO_ALERT and not args.no_sound
    audio_mgr = AudioAlertManager(enabled=audio_enabled)

    # 2. Initialize Detection Engine
    detector = FireSightDetector(
        base_model_path=args.base_model,
        custom_weights_path=args.fire_weights,
        enable_demo_flame=args.demo_fire,
        conf_person=args.conf,
        conf_fire=args.fire_conf,
        conf_smoke=args.smoke_conf,
        enable_smoke=not args.no_smoke,
    )

    # 3. Initialize HUD Overlay Renderer
    hud = HUDOverlay()

    # 4. Open Camera Stream
    cap = open_video_capture(args.camera, args.width, args.height, args.mock)
    if cap is None or not cap.isOpened():
        print(f"[FireSight] ERROR: Unable to access camera input '{args.camera}'.")
        print("\nTroubleshooting Suggestions:")
        print(" 1. Ensure your webcam is plugged in and permissions are granted.")
        print(" 2. If camera is in use or unavailable, test synthetic mode:")
        print("    python main.py --mock")
        print(" 3. If using an external USB camera, try device index 1:")
        print("    python main.py --camera 1")
        sys.exit(1)

    window_name = "FireSight-AI : Real-Time CCTV Surveillance"
    cv2.namedWindow(window_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(window_name, args.width, args.height)

    # FPS Calculation tracking
    prev_time = time.time()
    fps_smooth = 30.0

    # Notification & Cooldown states
    toast_message = None
    toast_expiry = 0.0
    last_auto_save_time = 0.0
    frame_counter = 0

    print("\n[FireSight] Surveillance loop started successfully.")
    print("  -> Press [Q] or [ESC] to safely exit.")
    print("  -> Press [S] to save alert screenshot to 'alerts/'.")
    print("  -> Press [K] to toggle Smoke Detection on/off.")
    print("  -> Press [M] to toggle audio warning beeps.")
    print("  -> Press [+] or [-] to adjust fire sensitivity.\n")

    try:
        while True:
            ret, frame = cap.read()
            if not ret or frame is None:
                # If reading from video file, loop or terminate
                if isinstance(cap, MockCameraStream):
                    continue
                print("[FireSight] Video feed ended or camera disconnected.")
                break

            frame_counter += 1

            # 1. Calculate Smoothed FPS
            curr_time = time.time()
            dt = curr_time - prev_time
            prev_time = curr_time
            if dt > 0:
                current_fps = 1.0 / dt
                # Exponential moving average for stable display
                fps_smooth = (0.85 * fps_smooth) + (0.15 * current_fps)

            # 2. Run Unified Detection Pipeline
            detections, counts, is_alert, alert_msgs = detector.process_frame(frame)

            # 3. Audio & Auto-Save Alerts
            if is_alert:
                audio_mgr.trigger_alert()

                # Auto-save frame on newly detected alert
                if args.auto_save and (curr_time - last_auto_save_time >= AUTO_SAVE_COOLDOWN_SECONDS):
                    last_auto_save_time = curr_time
                    saved_path = save_alert_frame(frame, prefix="auto_alert")
                    toast_message = f"[AUTO-SAVED] {saved_path}"
                    toast_expiry = curr_time + SNAPSHOT_MESSAGE_DURATION

            # 4. Check Toast Expiration
            active_toast = toast_message if curr_time < toast_expiry else None

            # 5. Render HUD Elements & Bounding Boxes
            display_frame = frame.copy()
            hud.draw_detections(display_frame, detections)
            hud.draw_hud(
                frame=display_frame,
                fps=fps_smooth,
                is_alert=is_alert,
                alert_messages=alert_msgs,
                counts=counts,
                demo_active=detector.enable_demo_flame,
                toast_message=active_toast,
                frame_idx=frame_counter,
                audio_muted=not audio_mgr.enabled,
                smoke_enabled=detector.enable_smoke,
            )

            # 6. Display Video Stream
            cv2.imshow(window_name, display_frame)

            # 7. Key Controls Listener
            key = cv2.waitKey(1) & 0xFF

            # Exit: 'q', 'Q', or ESC (key code 27)
            if key in (ord('q'), ord('Q'), 27):
                print("[FireSight] Exit requested by user.")
                break

            # Save Screenshot: 's' or 'S'
            elif key in (ord('s'), ord('S')):
                saved_path = save_alert_frame(display_frame, prefix="alert")
                toast_message = f"[SAVED] {saved_path}"
                toast_expiry = time.time() + SNAPSHOT_MESSAGE_DURATION

            # Toggle Smoke Detection: 'k' or 'K'
            elif key in (ord('k'), ord('K')):
                is_active = detector.toggle_smoke()
                state_str = "ENABLED" if is_active else "DISABLED"
                print(f"[FireSight] Smoke Detection: {state_str}")
                toast_message = f"Smoke Detection: {state_str}"
                toast_expiry = time.time() + 2.0

            # Toggle Demo Flame Heuristic: 'd' or 'D'
            elif key in (ord('d'), ord('D')):
                is_active = detector.toggle_demo_flame()
                state_str = "ENABLED" if is_active else "DISABLED"
                print(f"[FireSight] Demo Flame Heuristic: {state_str}")
                toast_message = f"Demo Flame Fallback: {state_str}"
                toast_expiry = time.time() + 2.0

            # Toggle Audio Alerts: 'm' or 'M'
            elif key in (ord('m'), ord('M')):
                is_active = audio_mgr.toggle()
                state_str = "ENABLED" if is_active else "MUTED"
                print(f"[FireSight] Sound Alert: {state_str}")
                toast_message = f"Audio Alert: {state_str}"
                toast_expiry = time.time() + 2.0

            # Increase Sensitivity (lower threshold): '+' or '='
            elif key in (ord('+'), ord('=')):
                new_conf = detector.adjust_fire_conf(-0.04)
                print(f"[FireSight] Sensitivity increased: {new_conf:.2f}")
                toast_message = f"Fire Sensitivity: HIGH ({new_conf:.2f})"
                toast_expiry = time.time() + 2.0

            # Decrease Sensitivity (raise threshold): '-' or '_'
            elif key in (ord('-'), ord('_')):
                new_conf = detector.adjust_fire_conf(+0.04)
                print(f"[FireSight] Sensitivity decreased: {new_conf:.2f}")
                toast_message = f"Fire Sensitivity: STRICT ({new_conf:.2f})"
                toast_expiry = time.time() + 2.0

    except KeyboardInterrupt:
        print("\n[FireSight] Interrupted by user.")
    finally:
        # Safe release of camera stream and OpenCV windows
        print("[FireSight] Releasing camera stream...")
        cap.release()
        cv2.destroyAllWindows()
        print("[FireSight] Shutdown complete. Stay safe!")


if __name__ == "__main__":
    main()
