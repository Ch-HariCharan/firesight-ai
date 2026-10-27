"""
FireSight-AI: Vision Detection Engine
Combines Ultralytics YOLO11 for human occupant detection with a specialized
fire neural network and an instant-demo color heuristic fallback for lighter/match flames.
"""

from dataclasses import dataclass
import os
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np
from ultralytics import YOLO

from .config import (
    DEFAULT_BASE_MODEL,
    DEFAULT_CUSTOM_MODEL,
    CONFIDENCE_PERSON,
    CONFIDENCE_FIRE,
    ENABLE_DEMO_FLAME,
    DEMO_FLAME_HSV_LOWER,
    DEMO_FLAME_HSV_UPPER,
    DEMO_FLAME_MIN_AREA,
    DEMO_FLAME_MAX_AREA,
    INFERENCE_SIZE,
)


@dataclass
class DetectionResult:
    box: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    label: str                     # "Person", "Fire", "Fire (Demo)"
    color: Tuple[int, int, int]    # BGR


class FireSightVisionDetector:
    """
    AI Vision detector running YOLO11 for person detection, coupled with
    either a fine-tuned deep learning fire model or a color-heuristic demo fallback.
    """

    def __init__(
        self,
        base_model_path: Optional[str] = None,
        custom_weights_path: Optional[str] = None,
        enable_demo: bool = ENABLE_DEMO_FLAME,
    ):
        self.enable_demo = enable_demo

        # 1. Load YOLO11 Base Model (Person detection)
        base_path = str(base_model_path or DEFAULT_BASE_MODEL)
        if not os.path.exists(base_path):
            base_path = "yolo11n.pt"  # Ultralytics will auto-download if missing
        print(f"[VisionDetector] Loading Base YOLO11 model from: {base_path}")
        self.base_model = YOLO(base_path)

        # 2. Check for Custom Fire/Smoke Deep Learning Model
        custom_path = str(custom_weights_path or DEFAULT_CUSTOM_MODEL)
        self.custom_model: Optional[YOLO] = None
        self.custom_class_map: Dict[int, str] = {}

        if os.path.exists(custom_path):
            try:
                print(f"[VisionDetector] Loading Custom Fire/Smoke weights: {custom_path}")
                self.custom_model = YOLO(custom_path)
                for cid, cname in self.custom_model.names.items():
                    cname_l = cname.lower()
                    if "fire" in cname_l or "flame" in cname_l:
                        self.custom_class_map[cid] = "Fire"
                    elif "smoke" in cname_l:
                        self.custom_class_map[cid] = "Smoke"
            except Exception as e:
                print(f"[VisionDetector] Warning: Could not load custom model ({e}).")

    def _detect_demo_flames(self, frame: np.ndarray) -> List[DetectionResult]:
        """
        DEMO FALLBACK: Color-based heuristic mask for detecting bright orange/yellow
        lighter and matchstick flames without needing fine-tuned weights.
        """
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, DEMO_FLAME_HSV_LOWER, DEMO_FLAME_HSV_UPPER)

        # Morphological opening to eliminate isolated pixel noise
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.dilate(mask, kernel, iterations=2)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        demo_detections: List[DetectionResult] = []

        h, w = frame.shape[:2]
        total_pixels = h * w

        for cnt in contours:
            area = cv2.contourArea(cnt)
            if area < DEMO_FLAME_MIN_AREA or area > DEMO_FLAME_MAX_AREA:
                continue

            # Skip huge room areas (walls, curtains)
            if (area / total_pixels) > 0.05:
                continue

            x, y, cw, ch = cv2.boundingRect(cnt)
            roi = frame[y : y + ch, x : x + cw]
            if roi.size == 0:
                continue

            # Core brightness check in Red and Value channel
            mean_v = np.mean(hsv[y : y + ch, x : x + cw, 2])
            mean_r = np.mean(roi[:, :, 2])
            if mean_v < 180 or mean_r < 170:
                continue

            # Mock confidence score proportional to core brightness & compactness
            compactness = area / float(cw * ch)
            mock_conf = round(min(0.96, max(0.65, (mean_v / 255.0) * 0.7 + compactness * 0.3)), 2)

            demo_detections.append(
                DetectionResult(
                    box=(x, y, x + cw, y + ch),
                    confidence=mock_conf,
                    label="Fire (Demo)",
                    color=(0, 69, 255),  # High-visibility Flame Orange
                )
            )

        return demo_detections

    def process_frame(
        self, frame: np.ndarray
    ) -> Tuple[List[DetectionResult], int, bool, float, np.ndarray]:
        """
        Processes a single frame:
        - Runs YOLO11 for Person (class 0)
        - Runs Custom Fire model OR Demo heuristic fallback
        - Returns (detections, person_count, is_fire, max_fire_conf, annotated_frame)
        """
        detections: List[DetectionResult] = []
        person_count = 0
        is_fire = False
        max_fire_conf = 0.0

        # A. YOLO11 Person Detection
        try:
            base_results = self.base_model(
                frame, verbose=False, conf=CONFIDENCE_PERSON, imgsz=INFERENCE_SIZE
            )
            if base_results and len(base_results) > 0:
                for box in base_results[0].boxes:
                    cls_id = int(box.cls[0].item())
                    conf = float(box.conf[0].item())
                    if cls_id == 0:  # Person
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        detections.append(
                            DetectionResult(
                                box=(x1, y1, x2, y2),
                                confidence=conf,
                                label="Person",
                                color=(255, 190, 0),  # Cyan
                            )
                        )
                        person_count += 1
        except Exception as e:
            print(f"[VisionDetector] Base inference error: {e}")

        # B. Deep Learning Fire Detection
        dl_fire_found = False
        if self.custom_model is not None:
            try:
                c_results = self.custom_model(
                    frame, verbose=False, conf=CONFIDENCE_FIRE, imgsz=INFERENCE_SIZE
                )
                if c_results and len(c_results) > 0:
                    for box in c_results[0].boxes:
                        cid = int(box.cls[0].item())
                        conf = float(box.conf[0].item())
                        label = self.custom_class_map.get(cid, "Threat")
                        if label == "Fire":
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            detections.append(
                                DetectionResult(
                                    box=(x1, y1, x2, y2),
                                    confidence=conf,
                                    label="Fire",
                                    color=(0, 69, 255),
                                )
                            )
                            is_fire = True
                            dl_fire_found = True
                            max_fire_conf = max(max_fire_conf, conf)
            except Exception as e:
                print(f"[VisionDetector] Custom model inference error: {e}")

        # C. Demo Fallback (if enabled and no neural fire detected)
        if self.enable_demo and not dl_fire_found:
            demo_fires = self._detect_demo_flames(frame)
            for df in demo_fires:
                detections.append(df)
                is_fire = True
                max_fire_conf = max(max_fire_conf, df.confidence)

        # D. Annotate Frame with Modern Glassmorphic CCTV HUD
        annotated = frame.copy()
        self._draw_annotations(annotated, detections, person_count, is_fire, max_fire_conf)

        return detections, person_count, is_fire, max_fire_conf, annotated

    def _draw_annotations(
        self,
        frame: np.ndarray,
        detections: List[DetectionResult],
        person_count: int,
        is_fire: bool,
        max_fire_conf: float,
    ) -> None:
        """Renders bounding boxes, badges, and top status HUD."""
        h, w = frame.shape[:2]

        # 1. Draw Bounding Boxes with Corner Accents
        for det in detections:
            x1, y1, x2, y2 = det.box
            color = det.color
            conf_str = f"{int(det.confidence * 100)}%"
            label_text = f"{det.label}: {conf_str}"

            # Box outline & corner accents
            cv2.rectangle(frame, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)
            c_len = min(12, max(6, int(min(x2 - x1, y2 - y1) * 0.25)))
            # Corners
            cv2.line(frame, (x1, y1), (x1 + c_len, y1), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y1), (x1, y1 + c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y1), (x2 - c_len, y1), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y1), (x2, y1 + c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y2), (x1 + c_len, y2), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x1, y2), (x1, y2 - c_len), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y2), (x2 - c_len, y2), color, 2, cv2.LINE_AA)
            cv2.line(frame, (x2, y2), (x2, y2 - c_len), color, 2, cv2.LINE_AA)

            # Label badge
            (tw, th), bl = cv2.getTextSize(label_text, cv2.FONT_HERSHEY_SIMPLEX, 0.45, 1)
            by1 = max(0, y1 - th - bl - 4)
            by2 = y1
            cv2.rectangle(frame, (x1, by1), (x1 + tw + 8, by2), color, -1)
            text_col = (0, 0, 0) if (color[0] + color[1] + color[2] > 380) else (255, 255, 255)
            cv2.putText(
                frame,
                label_text,
                (x1 + 4, by2 - bl - 1),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                text_col,
                1,
                cv2.LINE_AA,
            )

        # 2. Semi-Transparent Top CCTV Header Bar
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (w, 42), (15, 15, 15), -1)
        cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

        # Left: Brand
        cv2.putText(
            frame,
            "FIRESIGHT-AI | VISION NODE",
            (16, 26),
            cv2.FONT_HERSHEY_DUPLEX,
            0.55,
            (250, 250, 250),
            1,
            cv2.LINE_AA,
        )

        # Center: Threat Status Badge
        if is_fire:
            badge_text = f"CRITICAL: FIRE DETECTED ({int(max_fire_conf * 100)}%)"
            badge_bg = (30, 30, 220)  # Red
        else:
            badge_text = "STATUS: ALL CLEAR"
            badge_bg = (40, 160, 50)  # Green

        (bw, bh), _ = cv2.getTextSize(badge_text, cv2.FONT_HERSHEY_DUPLEX, 0.48, 1)
        bx1 = (w // 2) - (bw // 2) - 10
        cv2.rectangle(frame, (bx1, 8), (bx1 + bw + 20, 34), badge_bg, -1)
        cv2.putText(
            frame,
            badge_text,
            (bx1 + 10, 26),
            cv2.FONT_HERSHEY_DUPLEX,
            0.48,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )

        # Right: People Count
        p_text = f"PEOPLE: {person_count}"
        cv2.putText(
            frame,
            p_text,
            (w - 140, 26),
            cv2.FONT_HERSHEY_DUPLEX,
            0.50,
            (255, 190, 0),
            1,
            cv2.LINE_AA,
        )

        # 3. Flashing Border if Fire
        if is_fire:
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), (0, 0, 230), 4)
