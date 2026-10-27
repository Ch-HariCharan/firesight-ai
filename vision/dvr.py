"""
FireSight-AI: Pre-Roll DVR (Rolling Video Buffer)
Maintains a rolling queue of the last 300 frames (~10 seconds) in memory.
When a fire crisis is triggered, flushes and encodes this buffer into 'incident.mp4'.
"""

from collections import deque
from datetime import datetime
from pathlib import Path
import threading
from typing import Optional
import cv2
import numpy as np

from .config import DVR_BUFFER_MAX_FRAMES, INCIDENTS_DIR, INCIDENT_OUTPUT_FPS


class PreRollDVR:
    """
    Circular in-memory DVR buffer storing recent frames for incident reconstruction.
    """

    def __init__(self, maxlen: int = DVR_BUFFER_MAX_FRAMES):
        self.buffer = deque(maxlen=maxlen)
        self.lock = threading.Lock()
        self.is_saving = False

        # Ensure output directory exists
        INCIDENTS_DIR.mkdir(parents=True, exist_ok=True)

    def append(self, frame: np.ndarray) -> None:
        """Appends a copy of the current raw or annotated frame to the rolling buffer."""
        with self.lock:
            self.buffer.append(frame.copy())

    def save_incident_clip(
        self,
        prefix: str = "incident",
        custom_name: Optional[str] = None,
    ) -> Optional[Path]:
        """
        Dumps the rolling 300-frame buffer to an MP4 video file.
        Runs safely in a background worker or synchronous call.
        Returns the saved file Path.
        """
        with self.lock:
            if len(self.buffer) == 0:
                print("[DVR] Buffer is empty; cannot export incident video.")
                return None
            # Snapshot of frames in buffer
            frames_to_write = list(self.buffer)

        # File naming
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.mp4" if not custom_name else custom_name
        output_path = INCIDENTS_DIR / filename
        default_link = INCIDENTS_DIR / "incident.mp4"

        h, w = frames_to_write[0].shape[:2]

        # Use mp4v or avc1 codec
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        writer = cv2.VideoWriter(
            str(output_path), fourcc, INCIDENT_OUTPUT_FPS, (w, h)
        )

        for f in frames_to_write:
            writer.write(f)
        writer.release()

        # Also write / copy to default 'incident.mp4' for standard reference
        try:
            import shutil
            shutil.copyfile(str(output_path), str(default_link))
        except Exception as e:
            print(f"[DVR] Warning copying to incident.mp4: {e}")

        print(f"[DVR] Pre-roll buffer successfully exported ({len(frames_to_write)} frames) -> {output_path}")
        return output_path

    def trigger_async_save(self, on_complete=None) -> None:
        """Triggers incident video export in a non-blocking background thread."""
        if self.is_saving:
            return  # Already exporting, avoid duplicate concurrent writes

        def worker():
            self.is_saving = True
            try:
                clip_path = self.save_incident_clip()
                if on_complete and clip_path:
                    on_complete(clip_path)
            finally:
                self.is_saving = False

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
