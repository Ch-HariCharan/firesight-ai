"""
FireSight-AI Camera & CCTV Stream Manager
Provides thread-safe multi-source video capture, inference execution,
dynamic CCTV/Webcam hot-switching, and telemetry metrics for the Web Dashboard.
"""

from datetime import datetime
import os
import sys
import threading
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import quote, urlparse, urlunparse
import cv2
import numpy as np

from audio_alert import AudioAlertManager
from config import (
    ALERTS_DIR,
    DEFAULT_BASE_MODEL,
    DEFAULT_CAMERA_INDEX,
    DEFAULT_CUSTOM_FIRE_MODEL,
    DEFAULT_FRAME_HEIGHT,
    DEFAULT_FRAME_WIDTH,
    ENABLE_AUDIO_ALERT,
)
from detector import FireSightDetector
from hud import HUDOverlay
from mock_camera import MockCameraStream


def build_cctv_url(
    source: str,
    username: str = "",
    password: str = "",
    protocol: str = "rtsp",
    port: str = "",
    stream_path: str = "",
) -> str:
    """
    Constructs a valid RTSP/HTTP CCTV URL from structured credentials or a raw URL/IP.
    Safely URL-encodes special characters in Camera ID (username) and Password.
    """
    raw = (source or "").strip()
    if not raw:
        return "0"

    if raw.lower() in ("mock", "phone") or raw.isdigit() or os.path.exists(raw):
        return raw

    proto = (protocol or "rtsp").strip().lower().rstrip(":/")
    if proto not in ("rtsp", "rtsps", "http", "https"):
        proto = "rtsp"

    # Prepend scheme if user entered only an IP/hostname (e.g. 192.168.1.100 or 192.168.1.100/stream1)
    if "://" not in raw:
        raw = f"{proto}://{raw}"

    parsed = urlparse(raw)
    scheme = parsed.scheme or proto

    # Extract host & port cleanly even if user supplied explicit port
    hostname = parsed.hostname or ""
    effective_port = parsed.port
    if port and str(port).strip().isdigit() and not effective_port:
        effective_port = int(str(port).strip())

    # Use explicit ID/password if provided, otherwise preserve URL-embedded credentials
    user_val = username.strip() if username else (parsed.username or "")
    pass_val = password if password != "" else (parsed.password or "")

    # Build netloc
    host_part = hostname
    if effective_port:
        host_part = f"{hostname}:{effective_port}"

    if user_val:
        enc_user = quote(user_val, safe="")
        enc_pass = quote(pass_val, safe="")
        auth_part = f"{enc_user}:{enc_pass}@" if pass_val != "" else f"{enc_user}@"
        netloc = f"{auth_part}{host_part}"
    else:
        netloc = host_part or parsed.netloc

    # Path handling: use parsed path if present, else optional stream_path
    path_part = parsed.path or ""
    if (not path_part or path_part == "/") and stream_path and stream_path.strip():
        sp = stream_path.strip()
        path_part = sp if sp.startswith("/") else f"/{sp}"

    return urlunparse((scheme, netloc, path_part, parsed.params, parsed.query, ""))


def mask_stream_credentials(source: str) -> str:
    """Masks embedded password in RTSP/HTTP URLs for safe logging and UI display."""
    s = (source or "").strip()
    if "://" not in s:
        return s
    try:
        parsed = urlparse(s)
        if parsed.password is None:
            return s
        host_part = parsed.hostname or ""
        if parsed.port:
            host_part = f"{host_part}:{parsed.port}"
        user_part = parsed.username or ""
        netloc = f"{user_part}:****@{host_part}" if user_part else host_part
        return urlunparse((parsed.scheme, netloc, parsed.path, parsed.params, parsed.query, ""))
    except Exception:
        return s


class PhoneCameraStream:
    """
    Thread-safe push-based video source fed by frames uploaded from a mobile phone browser.
    Implements OpenCV VideoCapture-compatible .isOpened(), .read(), and .release().
    """

    def __init__(self):
        self._lock = threading.Lock()
        self._event = threading.Event()
        self._latest_frame: Optional[np.ndarray] = None
        self._opened = True

    def isOpened(self) -> bool:
        return self._opened

    def push_jpeg(self, jpeg_bytes: bytes, rotation: int = 0) -> bool:
        if not self._opened or not jpeg_bytes:
            return False
        arr = np.frombuffer(jpeg_bytes, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None or frame.size == 0:
            return False
        if rotation == 90:
            frame = cv2.rotate(frame, cv2.ROTATE_90_CLOCKWISE)
        elif rotation == 180:
            frame = cv2.rotate(frame, cv2.ROTATE_180)
        elif rotation == 270:
            frame = cv2.rotate(frame, cv2.ROTATE_90_COUNTERCLOCKWISE)
        with self._lock:
            self._latest_frame = frame
        self._event.set()
        return True

    def read(self):
        if not self._opened:
            return False, None
        # Wait briefly for a fresh frame from the phone
        triggered = self._event.wait(timeout=0.25)
        if not self._opened:
            return False, None
        if triggered:
            self._event.clear()
        with self._lock:
            if self._latest_frame is None:
                return False, None
            return True, self._latest_frame.copy()

    def release(self):
        self._opened = False
        self._event.set()


class CameraStreamManager:
    """
    Central background engine running video capture, detection, and telemetry.
    Supports seamless hot-switching between:
    - Built-in Laptop Webcam (Index 0)
    - External USB Cameras (Index 1, 2)
    - IP / CCTV RTSP & HTTP Streams (rtsp://..., http://...)
    - Video Files (*.mp4, *.avi)
    - Synthetic Simulation Feed (mock)
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.running = False
        self.thread: Optional[threading.Thread] = None

        # Core Engines
        self.detector = FireSightDetector()
        self.hud = HUDOverlay()
        self.audio_mgr = AudioAlertManager(enabled=ENABLE_AUDIO_ALERT)

        # Stream State
        self.current_source: str = str(DEFAULT_CAMERA_INDEX)
        self.cap: Any = None
        self.latest_frame: Optional[np.ndarray] = None
        self.latest_jpeg: Optional[bytes] = None

        # Telemetry & Incident Logs
        self.metrics: Dict[str, Any] = {
            "is_connected": False,
            "camera_source": self.current_source,
            "source_type": "Laptop Webcam",
            "person_count": 0,
            "fire_detected": False,
            "fire_confidence": 0.0,
            "smoke_detected": False,
            "smoke_confidence": 0.0,
            "status": "SAFE",
            "fps": 0.0,
            "latency_ms": 0.0,
            "fire_conf_thresh": self.detector.conf_fire,
            "sound_enabled": self.audio_mgr.enabled,
            "smoke_enabled": self.detector.enable_smoke,
            "error_message": None,
        }
        self.incident_log: List[Dict[str, Any]] = []

        # Start initial camera connection & capture thread
        self.start(self.current_source)

    def _determine_source_type(self, source: str) -> str:
        s = source.strip().lower()
        if s == "mock":
            return "Simulation Feed"
        elif s == "phone":
            return "Phone Camera"
        elif s.startswith("rtsp://"):
            return "RTSP CCTV Camera"
        elif s.startswith("http://") or s.startswith("https://"):
            return "IP Camera (HTTP)"
        elif s in ("0", "1", "2", "3"):
            return "Laptop Webcam" if s == "0" else f"USB Camera ({s})"
        elif os.path.exists(source):
            return "Video File"
        return "Custom Video Stream"

    def _open_capture(self, source: str):
        """Attempts to open the given video source."""
        s = source.strip()
        if s.lower() == "mock":
            print("[CameraManager] Connecting to Synthetic Mock Feed...")
            return MockCameraStream(width=DEFAULT_FRAME_WIDTH, height=DEFAULT_FRAME_HEIGHT)
        if s.lower() == "phone":
            print("[CameraManager] Switching to Mobile Phone Camera input...")
            return PhoneCameraStream()

        # Check integer index
        if s.isdigit():
            cam_idx = int(s)
            print(f"[CameraManager] Connecting to camera device index [{cam_idx}]...")
            if sys.platform.startswith("win"):
                cap = cv2.VideoCapture(cam_idx, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(cam_idx)
            else:
                cap = cv2.VideoCapture(cam_idx)

            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, DEFAULT_FRAME_WIDTH)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, DEFAULT_FRAME_HEIGHT)
                return cap
            return None
        else:
            # RTSP, HTTP, or File path
            masked = mask_stream_credentials(s)
            print(f"[CameraManager] Connecting to external stream/file: {masked}...")
            is_network_stream = s.lower().startswith(("rtsp://", "rtsps://", "http://", "https://"))
            if is_network_stream:
                # Prefer TCP transport and fast socket timeout so invalid IPs/credentials fail cleanly
                os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp|timeout;5000000")
                cap = cv2.VideoCapture(
                    s,
                    cv2.CAP_FFMPEG,
                    [
                        cv2.CAP_PROP_OPEN_TIMEOUT_MSEC,
                        5000,
                        cv2.CAP_PROP_READ_TIMEOUT_MSEC,
                        5000,
                    ],
                )
            else:
                cap = cv2.VideoCapture(s)

            if cap.isOpened():
                ret, test_frame = cap.read()
                if ret and test_frame is not None and test_frame.size > 0:
                    return cap
                cap.release()
            return None

    def start(self, source: str = "0"):
        """Starts video streaming worker thread."""
        with self.lock:
            if self.running:
                return

            self.current_source = str(source)
            self.cap = self._open_capture(self.current_source)
            self.running = True

            if self.cap is not None and self.cap.isOpened():
                self.metrics["is_connected"] = True
                self.metrics["error_message"] = None
            else:
                self.metrics["is_connected"] = False
                self.metrics["error_message"] = f"Could not connect to: {source}"

            self.metrics["camera_source"] = self.current_source
            self.metrics["source_type"] = self._determine_source_type(self.current_source)

            self.thread = threading.Thread(target=self._capture_loop, daemon=True)
            self.thread.start()

    def switch_camera(
        self,
        new_source: str,
        username: str = "",
        password: str = "",
        protocol: str = "rtsp",
        port: str = "",
        stream_path: str = "",
    ) -> Tuple[bool, str]:
        """Hot-switches camera source in real time (supports CCTV ID/password credentials)."""
        resolved_source = build_cctv_url(
            source=str(new_source),
            username=username,
            password=password,
            protocol=protocol,
            port=port,
            stream_path=stream_path,
        )
        masked_source = mask_stream_credentials(resolved_source)
        print(f"[CameraManager] Switching source to: {masked_source}")

        # Try opening new source first
        test_cap = self._open_capture(resolved_source)
        if test_cap is None or not test_cap.isOpened():
            err = f"Failed to connect to '{masked_source}'. Verify IP, port, ID, password, and stream path."
            print(f"[CameraManager] {err}")
            with self.lock:
                self.metrics["error_message"] = err
            return False, err

        # Safely swap active stream
        with self.lock:
            old_cap = self.cap
            self.cap = test_cap
            self.current_source = masked_source
            self.metrics["is_connected"] = True
            self.metrics["camera_source"] = masked_source
            self.metrics["source_type"] = self._determine_source_type(resolved_source)
            self.metrics["error_message"] = None

            # Reset tracker tracks for new perspective
            self.detector.tracker.active_tracks.clear()

        # Release old capture asynchronously
        if old_cap is not None:
            threading.Thread(target=old_cap.release, daemon=True).start()

        msg = f"Successfully connected to {self.metrics['source_type']} ({masked_source})"
        self.add_incident_log("CAMERA_SWITCH", msg, "INFO")
        return True, msg

    def set_sensitivity(self, conf_val: float) -> float:
        """Sets fire detection sensitivity threshold."""
        conf_val = round(max(0.15, min(0.70, float(conf_val))), 2)
        with self.lock:
            self.detector.conf_fire = conf_val
            self.detector.tracker.init_thresh_fire = conf_val
            self.metrics["fire_conf_thresh"] = conf_val
        return conf_val

    def toggle_sound(self) -> bool:
        """Toggles siren audio alerts."""
        with self.lock:
            enabled = self.audio_mgr.toggle()
            self.metrics["sound_enabled"] = enabled
        return enabled

    def toggle_smoke(self) -> bool:
        """Toggles smoke detection on/off."""
        with self.lock:
            enabled = self.detector.toggle_smoke()
            self.metrics["smoke_enabled"] = enabled
        self.add_incident_log(
            "SMOKE_CONFIG",
            f"Smoke detection {'ENABLED' if enabled else 'DISABLED'}",
            "INFO",
        )
        return enabled

    def add_incident_log(self, event_type: str, details: str, severity: str = "INFO"):
        """Appends an event to the chronological incident history."""
        time_str = datetime.now().strftime("%H:%M:%S")
        entry = {
            "time": time_str,
            "type": event_type,
            "details": details,
            "severity": severity,
        }
        with self.lock:
            self.incident_log.insert(0, entry)
            # Keep last 50 events
            if len(self.incident_log) > 50:
                self.incident_log.pop()

    def push_phone_frame(self, jpeg_bytes: bytes, rotation: int = 0) -> bool:
        """Accepts a JPEG frame from the mobile phone camera and feeds the detector."""
        cap_obj = self.cap
        if not isinstance(cap_obj, PhoneCameraStream):
            ok, _ = self.switch_camera("phone")
            if not ok:
                return False
            cap_obj = self.cap
        return cap_obj.push_jpeg(jpeg_bytes, rotation=rotation) if isinstance(cap_obj, PhoneCameraStream) else False

    def capture_snapshot(self, prefix: str = "cctv_alert") -> Optional[str]:
        """Saves current live frame to alerts/ directory and logs event."""
        with self.lock:
            frame_to_save = self.latest_frame.copy() if self.latest_frame is not None else None

        if frame_to_save is None and self.cap is not None and self.cap.isOpened():
            ret, frame = self.cap.read()
            if ret and frame is not None:
                frame_to_save = frame

        if frame_to_save is None:
            return None

        ALERTS_DIR.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.jpg"
        filepath = ALERTS_DIR / filename

        cv2.imwrite(str(filepath), frame_to_save)
        rel_path = f"alerts/{filename}"
        self.add_incident_log("SNAPSHOT_SAVED", f"Saved evidence to {filename}", "SUCCESS")
        return filename

    def _capture_loop(self):
        """Continuous background capture & inference loop."""
        prev_time = time.time()
        fps_smooth = 30.0
        frame_counter = 0

        while self.running:
            cap_obj = self.cap
            if cap_obj is None or not cap_obj.isOpened():
                time.sleep(0.1)
                continue

            ret, frame = cap_obj.read()
            if not ret or frame is None:
                # Video file or disconnect handling
                if isinstance(cap_obj, (MockCameraStream, PhoneCameraStream)):
                    time.sleep(0.01)
                    continue
                time.sleep(0.1)
                continue

            frame_counter += 1
            t_start = time.time()

            # 1. FPS calculation
            dt = t_start - prev_time
            prev_time = t_start
            if dt > 0:
                fps_smooth = (0.85 * fps_smooth) + (0.15 * (1.0 / dt))

            # 2. Run Deep Learning Detection Pipeline
            detections, counts, is_alert, alert_msgs = self.detector.process_frame(frame)
            latency_ms = (time.time() - t_start) * 1000.0

            # 3. Extract Threat Confidences
            fire_conf = 0.0
            smoke_conf = 0.0
            for d in detections:
                if d.label == "Fire":
                    fire_conf = max(fire_conf, d.confidence * 100.0)
                elif d.label == "Smoke":
                    smoke_conf = max(smoke_conf, d.confidence * 100.0)

            # 4. Trigger Audio Alert if Danger
            if is_alert:
                self.audio_mgr.trigger_alert()
                if counts["fire"] > 0 and (frame_counter % 30 == 0):
                    self.add_incident_log(
                        "FIRE_DETECTED",
                        f"Fire Threat Active ({fire_conf:.1f}% Confidence)",
                        "DANGER",
                    )
                elif counts["smoke"] > 0 and (frame_counter % 30 == 0):
                    self.add_incident_log(
                        "SMOKE_DETECTED",
                        f"Smoke Threat Active ({smoke_conf:.1f}% Confidence)",
                        "WARNING",
                    )

            # 5. Render HUD Overlays for Video Stream
            display_frame = frame.copy()
            self.hud.draw_detections(display_frame, detections)
            self.hud.draw_hud(
                frame=display_frame,
                fps=fps_smooth,
                is_alert=is_alert,
                alert_messages=alert_msgs,
                counts=counts,
                demo_active=self.detector.enable_demo_flame,
                frame_idx=frame_counter,
                audio_muted=not self.audio_mgr.enabled,
                smoke_enabled=self.detector.enable_smoke,
            )

            # 6. Encode Frame to JPEG for Web Stream
            ret_enc, jpeg_buf = cv2.imencode(
                ".jpg", display_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80]
            )
            if ret_enc:
                jpeg_bytes = jpeg_buf.tobytes()
            else:
                jpeg_bytes = None

            # 7. Update Thread-Safe Metrics
            status_label = "SAFE"
            if counts["fire"] > 0 and counts["smoke"] > 0:
                status_label = "ALERT: FIRE & SMOKE DETECTED"
            elif counts["fire"] > 0:
                status_label = "ALERT: FIRE DETECTED"
            elif counts["smoke"] > 0:
                status_label = "WARNING: SMOKE DETECTED"

            with self.lock:
                self.latest_frame = display_frame
                if jpeg_bytes is not None:
                    self.latest_jpeg = jpeg_bytes

                self.metrics.update({
                    "is_connected": True,
                    "person_count": counts.get("person", 0),
                    "fire_detected": counts.get("fire", 0) > 0,
                    "fire_confidence": round(fire_conf, 1),
                    "smoke_detected": counts.get("smoke", 0) > 0,
                    "smoke_confidence": round(smoke_conf, 1),
                    "status": status_label,
                    "fps": round(fps_smooth, 1),
                    "latency_ms": round(latency_ms, 1),
                })

            # Small sleep to throttle CPU
            time.sleep(0.005)

    def get_frame_jpeg(self) -> Optional[bytes]:
        with self.lock:
            return self.latest_jpeg

    def get_metrics(self) -> Dict[str, Any]:
        with self.lock:
            res = dict(self.metrics)
            res["incident_log"] = list(self.incident_log[:15])
            return res

    def stop(self):
        self.running = False
        if self.cap is not None:
            self.cap.release()
