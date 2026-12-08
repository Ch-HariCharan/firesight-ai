"""
FireSight-AI: Real-Time Computer Vision & Stream Processing Engine
Processes CCTV IP streams (RTSP/HTTP) or built-in webcam with:
1. YOLO11 deep learning inference for human occupant detection.
2. Color-based heuristic mask for instant demo lighter/match flame detection.
3. Automatic fallback to local webcam if an IP camera fails or is unavailable.
4. Multipart MJPEG video streaming for mobile devices and web clients.
"""

from datetime import datetime
import os
from pathlib import Path
import sys
import threading
import time
from typing import Any, Callable, Dict, List, Optional, Tuple

import cv2
import numpy as np
from ultralytics import YOLO


class VideoProcessor:
    """
    Thread-safe video capture, AI detection pipeline, and MJPEG stream generator.
    Supports dynamic hot-switching between RTSP/HTTP CCTV streams and local webcams.
    """

    def __init__(self, camera_source: str = "0"):
        self.lock = threading.Lock()
        self.running = True
        self.active_source: str = str(camera_source).strip()
        self.source_type: str = "Webcam"
        self.cap: Optional[cv2.VideoCapture] = None

        # Thread-safe frame buffers
        self.latest_frame: Optional[np.ndarray] = None
        self.latest_jpeg: Optional[bytes] = None

        # Telemetry & Threat State
        self.is_fire_detected: bool = False
        self.threat_label: str = "NONE"
        self.threat_confidence: float = 0.0
        self.person_count: int = 0
        self.fps: float = 0.0

        # Alert listener callbacks (for WebSockets)
        self.alert_listeners: List[Callable[[Dict[str, Any]], None]] = []
        self._last_alert_status: str = "SAFE"

        # 1. Load YOLO11 Base Model (Person detection)
        self.base_model = self._load_yolo_model()

        # 2. Check for optional fine-tuned weights (D-Fire / Smoke)
        self.custom_model = self._load_custom_weights()

        # 3. Open Initial Video Source (with automatic webcam fallback)
        self._initialize_camera(self.active_source)

        # 4. Start background capture & AI inference loop
        self.thread = threading.Thread(target=self._capture_loop, daemon=True)
        self.thread.start()

    def _load_yolo_model(self) -> YOLO:
        """Finds or downloads YOLO11 nano model."""
        candidates = [
            Path(__file__).resolve().parent.parent.parent / "weights" / "yolo11n.pt",
            Path(__file__).resolve().parent / "weights" / "yolo11n.pt",
            Path("weights/yolo11n.pt"),
            Path("yolo11n.pt"),
        ]
        for candidate in candidates:
            if candidate.exists():
                print(f"[Vision] Loading YOLO11 base model from: {candidate}")
                return YOLO(str(candidate))

        print("[Vision] Model file not found locally. Auto-downloading yolo11n.pt...")
        return YOLO("yolo11n.pt")

    def _load_custom_weights(self) -> Optional[YOLO]:
        """Loads optional fine-tuned fire & smoke model if present."""
        candidates = [
            Path(__file__).resolve().parent.parent.parent / "weights" / "fire_smoke_yolo11.pt",
            Path(__file__).resolve().parent / "weights" / "fire_smoke_yolo11.pt",
            Path("weights/fire_smoke_yolo11.pt"),
        ]
        for candidate in candidates:
            if candidate.exists():
                try:
                    print(f"[Vision] Found custom fire/smoke model at: {candidate}")
                    return YOLO(str(candidate))
                except Exception as e:
                    print(f"[Vision] Notice: Could not load custom model ({e}). Using demo heuristics.")
        return None

    def _open_capture(self, source: str) -> Tuple[Optional[Any], str, bool]:
        """
        Attempts to open camera source.
        Returns: (capture_object, source_description, is_fallback)
        """
        clean_source = source.strip()

        # Direct simulation mode
        if clean_source.lower() == "mock":
            print("[Vision] Starting Synthetic CCTV Simulation Stream...")
            return self._create_mock_stream(), "Simulation (Mock Feed)", False

        is_device_index = clean_source.isdigit()

        if is_device_index:
            dev_idx = int(clean_source)
            print(f"[Vision] Connecting to local video device [{dev_idx}]...")
            if sys.platform.startswith("win"):
                cap = cv2.VideoCapture(dev_idx, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(dev_idx)
            else:
                cap = cv2.VideoCapture(dev_idx)

            if cap.isOpened():
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                ret, test_frame = cap.read()
                if ret and test_frame is not None:
                    return cap, f"Webcam (Device {dev_idx})", False

            print(f"[Vision] Local device [{dev_idx}] could not be opened. Checking synthetic fallback...")
            return self._create_mock_stream(), "Simulation Fallback (Mock Feed)", True

        # External IP Camera / RTSP / HTTP Stream
        print(f"[Vision] Connecting to IP CCTV stream: {clean_source}...")
        cap = cv2.VideoCapture(clean_source)

        # Verify stream can actually read a valid frame
        if cap.isOpened():
            ret, test_frame = cap.read()
            if ret and test_frame is not None and test_frame.size > 0:
                return cap, f"IP CCTV ({clean_source})", False
            cap.release()

        # CRITICAL DEMO FALLBACK: IP stream unreachable -> fallback to Device 0
        print(f"[Vision] WARNING: IP stream '{clean_source}' failed to connect or provide frames.")
        print("[Vision] DEMO FALLBACK: Seamlessly engaging local laptop webcam (Device 0)...")

        if sys.platform.startswith("win"):
            fb_cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
            if not fb_cap.isOpened():
                fb_cap = cv2.VideoCapture(0)
        else:
            fb_cap = cv2.VideoCapture(0)

        if fb_cap.isOpened():
            fb_cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            fb_cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            ret, test_frame = fb_cap.read()
            if ret and test_frame is not None:
                return fb_cap, "Webcam Fallback (Device 0)", True

        # Final safety net: If even device 0 is busy/in use, fallback to simulation so presentation never breaks
        print("[Vision] DEMO FALLBACK: Webcam not accessible. Activating Synthetic CCTV Stream...")
        return self._create_mock_stream(), "Simulation Fallback (Mock Feed)", True

    def _create_mock_stream(self):
        """Creates a synthetic CCTV stream if physical camera is busy or unavailable."""
        try:
            # Check if mock_camera.py exists in parent or local
            sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
            from mock_camera import MockCameraStream
            return MockCameraStream(width=1280, height=720, fps=30)
        except Exception:
            # Inline fallback generator
            class BasicMockStream:
                def __init__(self):
                    self.idx = 0
                def isOpened(self):
                    return True
                def read(self):
                    self.idx += 1
                    t = self.idx / 30.0
                    frame = np.full((720, 1280, 3), (35, 38, 46), dtype=np.uint8)
                    cv2.putText(frame, "SYNTHETIC CCTV BACKUP FEED", (400, 360), cv2.FONT_HERSHEY_DUPLEX, 0.8, (0, 215, 255), 2)
                    return True, frame
                def release(self):
                    pass
            return BasicMockStream()

    def _initialize_camera(self, source: str) -> bool:
        """Initializes or reinitializes video capture."""
        cap, source_desc, is_fallback = self._open_capture(source)
        if cap is not None and cap.isOpened():
            self.cap = cap
            self.source_type = source_desc
            if is_fallback:
                self.active_source = "0 (Webcam Fallback)"
            else:
                self.active_source = source
            print(f"[Vision] Camera initialized successfully: {self.source_type}")
            return True

        print(f"[Vision] ERROR: Unable to initialize camera input '{source}' or fallback.")
        return False

    def set_camera(self, new_source: str) -> Dict[str, Any]:
        """
        Hot-swaps the video input source dynamically.
        Called by the mobile app's 'Connect' button.
        """
        new_source = str(new_source).strip()
        print(f"[Vision] Request to switch camera source to: '{new_source}'")

        test_cap, source_desc, is_fallback = self._open_capture(new_source)
        if test_cap is None or not test_cap.isOpened():
            return {
                "success": False,
                "message": f"Failed to connect to '{new_source}' and fallback failed.",
                "active_source": self.active_source,
                "source_type": self.source_type,
            }

        with self.lock:
            old_cap = self.cap
            self.cap = test_cap
            self.source_type = source_desc
            self.active_source = "0 (Webcam Fallback)" if is_fallback else new_source
            self.is_fire_detected = False
            self.threat_confidence = 0.0

        # Close old capture handle asynchronously
        if old_cap is not None:
            threading.Thread(target=old_cap.release, daemon=True).start()

        msg = (
            f"Connected to {source_desc} (Seamless Fallback Engaged)"
            if is_fallback
            else f"Connected to {source_desc}"
        )
        return {
            "success": True,
            "message": msg,
            "active_source": self.active_source,
            "source_type": self.source_type,
            "is_fallback": is_fallback,
        }

    def _detect_demo_lighter_flame(
        self, frame: np.ndarray
    ) -> List[Dict[str, Any]]:
        """
        CRITICAL DEMO FALLBACK:
        Color-based heuristic detector specifically tuned to detect bright incandescent
        orange/yellow lighter and matchstick flames in real time without custom weights.
        """
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        # Yellow-Orange incandescent flame core HSV range
        # Hue: 0-28 (Red to Yellow), Saturation: 110-255, Value: 185-255 (blazing bright)
        lower_flame = np.array([0, 110, 185], dtype=np.uint8)
        upper_flame = np.array([28, 255, 255], dtype=np.uint8)
        mask = cv2.inRange(hsv, lower_flame, upper_flame)

        # Morphological filtering to eliminate isolated pixel noise
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        flame_boxes: List[Dict[str, Any]] = []

        h, w = frame.shape[:2]
        total_pixels = h * w

        for cnt in contours:
            area = cv2.contourArea(cnt)
            # Filter tiny sparks or whole rooms
            if area < 30 or area > 9000:
                continue

            # Ensure flame does not cover > 6% of the screen (flames are localized)
            if (area / total_pixels) > 0.06:
                continue

            bx, by, bw, bh = cv2.boundingRect(cnt)
            roi = frame[by : by + bh, bx : bx + bw]
            if roi.size == 0:
                continue

            # Verify incandescent core brightness in Red and Value channels
            mean_v = np.mean(hsv[by : by + bh, bx : bx + bw, 2])
            mean_r = np.mean(roi[:, :, 2])
            if mean_v < 185 or mean_r < 175:
                continue

            # Calculate confidence score proportional to core brightness
            compactness = area / float(bw * bh)
            confidence = round(
                min(0.98, max(0.75, (mean_v / 255.0) * 0.70 + compactness * 0.30)), 2
            )

            flame_boxes.append(
                {
                    "box": (bx, by, bx + bw, by + bh),
                    "confidence": confidence,
                    "label": "Fire (Demo)",
                    "color": (0, 69, 255),  # High-vis Flame Orange
                }
            )

        return flame_boxes

    def _draw_hud(
        self,
        frame: np.ndarray,
        detections: List[Dict[str, Any]],
        person_count: int,
        is_fire: bool,
        max_fire_conf: float,
        fps: float,
    ) -> None:
        """Draws bounding boxes, corner accents, and a modern CCTV HUD banner."""
        h, w = frame.shape[:2]

        # 1. Bounding Boxes with futuristic corner accents
        for det in detections:
            x1, y1, x2, y2 = det["box"]
            color = det["color"]
            conf_pct = int(round(det["confidence"] * 100))
            label = f"{det['label']}: {conf_pct}%"

            # Draw outer rectangle
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)

            # Draw corner accents
            c_len = min(14, max(6, int(min(x2 - x1, y2 - y1) * 0.22)))
            cv2.line(frame, (x1, y1), (x1 + c_len, y1), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y1), (x1, y1 + c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y1), (x2 - c_len, y1), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y1), (x2, y1 + c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y2), (x1 + c_len, y2), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y2), (x1, y2 - c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y2), (x2 - c_len, y2), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y2), (x2 - c_len, y2), color, 2, cv2.LINE_AA)

            # Badge pill
            (tw, th), bl = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.46, 1)
            by1 = max(45, y1 - th - bl - 4)
            by2 = by1 + th + bl + 4
            cv2.rectangle(frame, (x1, by1), (x1 + tw + 8, by2), color, -1)
            text_color = (0, 0, 0) if (color[0] + color[1] + color[2] > 380) else (255, 255, 255)
            cv2.putText(
                frame,
                label,
                (x1 + 4, by2 - bl - 1),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.46,
                text_color,
                1,
                cv2.LINE_AA,
            )

        # 2. Semi-transparent Top HUD Header
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 46), (15, 17, 23), -1)
        cv2.addWeighted(overlay, 0.78, frame, 0.22, 0, frame)

        # Left: Live branding
        cv2.putText(
            frame,
            "FIRESIGHT-AI | MOBILE GATEWAY",
            (14, 28),
            cv2.FONT_HERSHEY_DUPLEX,
            0.52,
            (250, 250, 250),
            1,
            cv2.LINE_AA,
        )

        # Center: Dynamic Status Badge
        if is_fire:
            status_text = f"🚨 FIRE DETECTED ({int(max_fire_conf * 100)}%)"
            badge_bg = (30, 30, 230)  # Red
        else:
            status_text = "🛡️ STATUS: ALL CLEAR"
            badge_bg = (40, 160, 50)  # Green

        (stw, sth), _ = cv2.getTextSize(status_text, cv2.FONT_HERSHEY_DUPLEX, 0.48, 1)
        sbx1 = (w // 2) - (stw // 2) - 10
        cv2.rectangle(frame, (sbx1, 8), (sbx1 + stw + 20, 38), badge_bg, -1)
        cv2.putText(
            frame,
            status_text,
            (sbx1 + 10, 28),
            cv2.FONT_HERSHEY_DUPLEX,
            0.48,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

        # Right: People Count & FPS
        hud_info = f"👥 {person_count} | {fps:.1f} FPS"
        (iw, _), _ = cv2.getTextSize(hud_info, cv2.FONT_HERSHEY_SIMPLEX, 0.46, 1)
        cv2.putText(
            frame,
            hud_info,
            (w - iw - 14, 28),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.46,
            (0, 215, 255),
            1,
            cv2.LINE_AA,
        )

        # 3. Flashing perimeter border during active fire
        if is_fire:
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 0, 230), 4)

    def _capture_loop(self) -> None:
        """Continuous background video acquisition, inference, and stream encoding."""
        prev_time = time.time()
        fps_smooth = 30.0

        while self.running:
            cap_obj = self.cap
            if cap_obj is None or not cap_obj.isOpened():
                time.sleep(0.08)
                continue

            ret, frame = cap_obj.read()
            if not ret or frame is None or frame.size == 0:
                time.sleep(0.02)
                continue

            now = time.time()
            dt = now - prev_time
            prev_time = now
            if dt > 0:
                fps_smooth = (0.85 * fps_smooth) + (0.15 * (1.0 / dt))

            detections: List[Dict[str, Any]] = []
            person_count = 0
            is_fire = False
            max_fire_conf = 0.0
            primary_threat = "NONE"

            # A. YOLO11 Base Inference: Human Occupant Detection
            try:
                base_results = self.base_model(
                    frame, verbose=False, conf=0.45, imgsz=480
                )
                if base_results and len(base_results) > 0:
                    for box in base_results[0].boxes:
                        cls_id = int(box.cls[0].item())
                        conf = float(box.conf[0].item())
                        if cls_id == 0:  # Class 0: Person
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            detections.append(
                                {
                                    "box": (x1, y1, x2, y2),
                                    "confidence": conf,
                                    "label": "Person",
                                    "color": (255, 190, 0),  # Neon Cyan
                                }
                            )
                            person_count += 1
            except Exception as e:
                pass

            # B. Deep Learning Fire Detection (if custom weights present)
            dl_fire_found = False
            if self.custom_model is not None:
                try:
                    c_results = self.custom_model(
                        frame, verbose=False, conf=0.40, imgsz=480
                    )
                    if c_results and len(c_results) > 0:
                        for box in c_results[0].boxes:
                            cid = int(box.cls[0].item())
                            conf = float(box.conf[0].item())
                            cname = self.custom_model.names.get(cid, "Threat").capitalize()
                            if "Fire" in cname or "Flame" in cname:
                                x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                                detections.append(
                                    {
                                        "box": (x1, y1, x2, y2),
                                        "confidence": conf,
                                        "label": "Fire",
                                        "color": (0, 69, 255),
                                    }
                                )
                                is_fire = True
                                dl_fire_found = True
                                max_fire_conf = max(max_fire_conf, conf)
                                primary_threat = "FIRE"
                except Exception:
                    pass

            # C. DEMO FALLBACK: Lighter Flame Color Heuristic
            if not dl_fire_found:
                demo_flames = self._detect_demo_lighter_flame(frame)
                for df in demo_flames:
                    detections.append(df)
                    is_fire = True
                    max_fire_conf = max(max_fire_conf, df["confidence"])
                    primary_threat = "FIRE_DEMO"

            # D. Render Annotations & HUD
            display_frame = frame.copy()
            self._draw_hud(
                display_frame, detections, person_count, is_fire, max_fire_conf, fps_smooth
            )

            # E. Encode to JPEG for MJPEG stream
            ret_enc, buf = cv2.imencode(
                ".jpg", display_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75]
            )
            jpeg_bytes = buf.tobytes() if ret_enc else None

            # F. Update Thread-Safe Attributes
            with self.lock:
                self.latest_frame = display_frame
                self.latest_jpeg = jpeg_bytes
                self.is_fire_detected = is_fire
                self.threat_label = primary_threat
                self.threat_confidence = max_fire_conf
                self.person_count = person_count
                self.fps = fps_smooth

            # G. Notify Alert Listeners on State Change or Active Fire
            current_status = "FIRE_DETECTED" if is_fire else "SAFE"
            if current_status != self._last_alert_status or is_fire:
                self._last_alert_status = current_status
                alert_payload = {
                    "status": current_status,
                    "threat_type": primary_threat if is_fire else None,
                    "confidence": int(round(max_fire_conf * 100)),
                    "person_count": person_count,
                    "timestamp": datetime.now().isoformat(),
                    "source": self.active_source,
                }
                self._broadcast_alert(alert_payload)

    def register_alert_listener(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        """Registers a callback for WebSocket alert broadcasts."""
        if callback not in self.alert_listeners:
            self.alert_listeners.append(callback)

    def unregister_alert_listener(self, callback: Callable[[Dict[str, Any]], None]) -> None:
        if callback in self.alert_listeners:
            self.alert_listeners.remove(callback)

    def _broadcast_alert(self, payload: Dict[str, Any]) -> None:
        """Pushes alert to all registered WebSocket listeners."""
        for listener in list(self.alert_listeners):
            try:
                listener(payload)
            except Exception:
                pass

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self.lock:
            return self.latest_jpeg

    def get_status(self) -> Dict[str, Any]:
        with self.lock:
            return {
                "status": "FIRE_DETECTED" if self.is_fire_detected else "SAFE",
                "threat_type": self.threat_label,
                "confidence": int(round(self.threat_confidence * 100)),
                "person_count": self.person_count,
                "active_source": self.active_source,
                "source_type": self.source_type,
                "fps": round(self.fps, 1),
                "timestamp": datetime.now().isoformat(),
            }

    def generate_mjpeg(self):
        """Yields JPEG multipart frames for HTTP StreamingResponse."""
        while self.running:
            jpeg = self.get_latest_jpeg()
            if jpeg is not None:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
                )
            time.sleep(0.033)  # ~30 FPS streaming
