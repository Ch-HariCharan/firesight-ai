"""
FireSight-AI Audio Alert Module
Provides asynchronous, non-blocking audio beeps for danger alerts.
Uses native Windows winsound when available, with throttled cooldown.
"""

import threading
import time
from typing import Optional

from config import (
    ENABLE_AUDIO_ALERT,
    AUDIO_ALERT_FREQUENCY_HZ,
    AUDIO_ALERT_DURATION_MS,
    AUDIO_COOLDOWN_SECONDS,
)

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


class AudioAlertManager:
    """
    Manages non-blocking audio alerts with cooldown throttling.
    Ensures zero impact on video stream FPS.
    """

    def __init__(
        self,
        enabled: bool = ENABLE_AUDIO_ALERT,
        frequency: int = AUDIO_ALERT_FREQUENCY_HZ,
        duration_ms: int = AUDIO_ALERT_DURATION_MS,
        cooldown_sec: float = AUDIO_COOLDOWN_SECONDS,
    ):
        self.enabled = enabled
        self.frequency = frequency
        self.duration_ms = duration_ms
        self.cooldown_sec = cooldown_sec
        self.last_beep_time = 0.0
        self._lock = threading.Lock()

    def toggle(self) -> bool:
        """Toggles sound alerts on/off."""
        self.enabled = not self.enabled
        return self.enabled

    def trigger_alert(self) -> None:
        """
        Triggers an audio beep in a background thread if enabled and cooldown has passed.
        """
        if not self.enabled:
            return

        now = time.time()
        with self._lock:
            if now - self.last_beep_time < self.cooldown_sec:
                return
            self.last_beep_time = now

        threading.Thread(target=self._play_beep, daemon=True).start()

    def _play_beep(self) -> None:
        """Background worker that plays the beep."""
        if HAS_WINSOUND:
            try:
                winsound.Beep(self.frequency, self.duration_ms)
            except Exception:
                pass
        else:
            # Fallback for non-windows terminals
            print("\a", end="", flush=True)
