"""
Flame Heuristic Detector Module
High-precision computer vision engine for real-time flame detection (lighter, candle, open fire).
Specifically engineered to completely reject skin tones, room lighting, wooden desks,
and yellow/orange clothing by enforcing an incandescent luminous-core requirement.
"""

from typing import List, Tuple
import cv2
import numpy as np

from config import (
    CONFIDENCE_HEURISTIC_FLAME,
    FLAME_MAX_AREA,
    FLAME_MAX_AREA_RATIO,
    FLAME_MIN_AREA,
    FLAME_MIN_CORE_BRIGHTNESS,
    FLAME_MIN_CORE_PIXELS,
    FLAME_MIN_CORE_R,
    FLAME_MIN_CORE_RATIO,
)


class FlameHeuristicDetector:
    """
    Detects active flames using dual-zone photometric analysis:
    1. Zone A (Incandescent Core): High-temperature radiant core (V >= 225, R >= 215).
       Passively illuminated surfaces (skin, tables, walls) NEVER possess this core.
    2. Zone B (Combustion Envelope): High-saturation amber/orange/red flame mantle.
    """

    def __init__(
        self,
        min_area: int = FLAME_MIN_AREA,
        max_area: int = FLAME_MAX_AREA,
        max_area_ratio: float = FLAME_MAX_AREA_RATIO,
        min_core_brightness: int = FLAME_MIN_CORE_BRIGHTNESS,
        min_core_r: int = FLAME_MIN_CORE_R,
        min_core_pixels: int = FLAME_MIN_CORE_PIXELS,
        min_core_ratio: float = FLAME_MIN_CORE_RATIO,
        base_confidence: float = CONFIDENCE_HEURISTIC_FLAME,
    ):
        self.min_area = min_area
        self.max_area = max_area
        self.max_area_ratio = max_area_ratio
        self.min_core_brightness = min_core_brightness
        self.min_core_r = min_core_r
        self.min_core_pixels = min_core_pixels
        self.min_core_ratio = min_core_ratio
        self.base_confidence = base_confidence

        # Morphological kernels
        self.kernel_open = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
        self.kernel_close = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))

    def detect(self, frame: np.ndarray) -> List[Tuple[int, int, int, int, float, str]]:
        """
        Processes a BGR frame and returns flame bounding boxes.
        Rejects all non-flame ambient objects.

        Returns:
            List of (x1, y1, x2, y2, confidence, label)
        """
        if frame is None or frame.size == 0:
            return []

        h, w = frame.shape[:2]
        frame_area = h * w
        max_allowed_area = min(self.max_area, int(frame_area * self.max_area_ratio))

        # 1. Color Space Decomposition
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        b, g, r = cv2.split(frame)
        hue, sat, val = cv2.split(hsv)

        # 2. Zone A: Incandescent Hot Core (Exclusive to luminous flames)
        # Even with auto-exposure, a flame core is intensely bright and saturated with warm light
        r_int = r.astype(np.int16)
        b_int = b.astype(np.int16)
        g_int = g.astype(np.int16)

        core_mask = (
            (val >= self.min_core_brightness) &
            (r >= self.min_core_r) &
            (g >= 130) &
            ((r_int - b_int) >= 45)
        )

        # 3. Zone B: Combustion Envelope (Saturated warm flame body)
        # Deep Orange/Amber Flame (Hue: 6 - 32)
        body_orange = (
            (hue >= 6) & (hue <= 32) &
            (sat >= 115) &
            (val >= 195) &
            (r >= 200) &
            ((r_int - b_int) >= 75)
        )

        # Intense Red Flame (Hue: 0 - 5 or 170 - 180)
        body_red = (
            ((hue <= 5) | (hue >= 170)) &
            (sat >= 120) &
            (val >= 195) &
            (r >= 195) &
            ((r_int - b_int) >= 80)
        )

        # Combined flame candidate mask
        candidate_mask = (core_mask | body_orange | body_red).astype(np.uint8) * 255

        # 4. Morphological Noise Cleanup
        candidate_mask = cv2.morphologyEx(candidate_mask, cv2.MORPH_OPEN, self.kernel_open)
        candidate_mask = cv2.morphologyEx(candidate_mask, cv2.MORPH_CLOSE, self.kernel_close)
        candidate_mask = cv2.dilate(candidate_mask, self.kernel_open, iterations=1)

        # 5. Contour Analysis
        contours, _ = cv2.findContours(
            candidate_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        detections = []
        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < self.min_area or area > max_allowed_area:
                continue

            x, y, cw, ch = cv2.boundingRect(cnt)

            # Aspect ratio check: flames flicker upwards; reject flat horizontal slabs (tables/shelves)
            aspect_ratio = cw / float(ch) if ch > 0 else 0
            if aspect_ratio > 2.5:
                continue

            # 6. CRITICAL LUMINOSITY VERIFICATION
            # A real flame MUST have a glowing incandescent core inside this bounding box!
            roi_core = core_mask[y : y + ch, x : x + cw]
            core_pixels = int(np.sum(roi_core))

            # If no incandescent core exists, it is just warm skin, furniture, or clothes -> REJECT!
            if core_pixels < self.min_core_pixels:
                continue

            core_ratio = core_pixels / float(area)
            if core_ratio < self.min_core_ratio:
                continue

            # Verify peak brightness inside the ROI
            roi_val = val[y : y + ch, x : x + cw]
            roi_r = r[y : y + ch, x : x + cw]
            if int(np.max(roi_val)) < self.min_core_brightness or int(np.max(roi_r)) < self.min_core_r:
                continue

            # Calculate dynamic confidence (84% - 96%)
            conf_boost = min(0.12, float(core_ratio) * 0.20)
            confidence = round(min(0.96, self.base_confidence + conf_boost), 2)

            # Padding box slightly for clean visual presentation
            pad_x = max(2, int(cw * 0.10))
            pad_y = max(2, int(ch * 0.10))
            x1 = max(0, x - pad_x)
            y1 = max(0, y - pad_y)
            x2 = min(w - 1, x + cw + pad_x)
            y2 = min(h - 1, y + ch + pad_y)

            detections.append((x1, y1, x2, y2, confidence, "Fire"))

        return detections
