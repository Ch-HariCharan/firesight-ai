"""
FireSight-AI: Alert Dispatcher Client
Dispatches high-priority alert webhooks to the FastAPI Backend containing
snapshot image bytes, occupant counts, threat confidence, and timestamp.
Includes client-side debouncing/cooldown to protect network bandwidth.
"""

from datetime import datetime
import threading
import time
from typing import Optional
import cv2
import numpy as np
import requests

from .config import ALERT_COOLDOWN_SECONDS, ALERT_WEBHOOK_URL


class AlertClient:
    """
    Thread-safe webhook dispatcher sending alert payloads to the Backend.
    """

    def __init__(self, webhook_url: str = ALERT_WEBHOOK_URL, cooldown: float = ALERT_COOLDOWN_SECONDS):
        self.webhook_url = webhook_url
        self.cooldown = cooldown
        self.last_alert_time = 0.0
        self.lock = threading.Lock()

    def send_alert(
        self,
        frame: np.ndarray,
        person_count: int,
        threat_type: str = "FIRE",
        confidence: float = 0.90,
    ) -> bool:
        """
        Sends an alert if cooldown has elapsed.
        Runs asynchronously in a background thread to prevent camera stutter.
        """
        now = time.time()
        with self.lock:
            if now - self.last_alert_time < self.cooldown:
                return False  # Cooldown active
            self.last_alert_time = now

        # Launch dispatch in background
        thread = threading.Thread(
            target=self._dispatch_worker,
            args=(frame.copy(), person_count, threat_type, confidence),
            daemon=True,
        )
        thread.start()
        return True

    def _dispatch_worker(
        self,
        frame: np.ndarray,
        person_count: int,
        threat_type: str,
        confidence: float,
    ) -> None:
        """Encodes snapshot to JPEG and sends POST request to backend /alerts."""
        try:
            # Encode frame to JPEG
            ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
            if not ret:
                print("[AlertClient] Error: Failed to encode snapshot image.")
                return

            image_bytes = buf.tobytes()
            timestamp_str = datetime.now().isoformat()

            files = {
                "snapshot": ("snapshot.jpg", image_bytes, "image/jpeg"),
            }
            data = {
                "person_count": str(person_count),
                "threat_type": threat_type,
                "confidence": f"{confidence:.2f}",
                "timestamp": timestamp_str,
            }

            print(f"[AlertClient] POSTing alert to {self.webhook_url} (People: {person_count}, Threat: {threat_type}, Conf: {confidence:.2f})...")
            resp = requests.post(self.webhook_url, files=files, data=data, timeout=4.0)

            if resp.status_code in (200, 201, 202):
                print(f"[AlertClient] Alert accepted by Backend -> Response: {resp.json()}")
            else:
                print(f"[AlertClient] Backend returned HTTP {resp.status_code}: {resp.text}")

        except requests.exceptions.ConnectionError:
            print(f"[AlertClient] Warning: Could not connect to Backend at {self.webhook_url}. Is backend running?")
        except Exception as e:
            print(f"[AlertClient] Unexpected error sending alert: {e}")
