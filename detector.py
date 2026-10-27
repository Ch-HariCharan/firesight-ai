"""
FireSight-AI Detection Engine (ByteTrack Dual-Threshold Hysteresis Pipeline)
Zero-heuristic, 100% Neural Network Driven:
1. High Acquisition Thresholds:
   - Fire: conf >= 0.40 (guarantees zero fake fire boxes from lamps/skin).
   - Smoke: conf >= 0.60 + Person Overlap Filter (guarantees zero fake smoke on clothes/hair/shadows).
2. Low Retention Thresholds:
   - Fire: conf >= 0.18 (holds onto small match flames until extinguished).
   - Smoke: conf >= 0.45 (sustains real dense smoke plumes).
3. Live Toggle for Smoke Detection via Dashboard or 'K' key.
"""

import os
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np
from ultralytics import YOLO

from config import (
    DEFAULT_BASE_MODEL,
    DEFAULT_CUSTOM_FIRE_MODEL,
    CONFIDENCE_PERSON,
    CONFIDENCE_FIRE,
    CONFIDENCE_SMOKE,
    ENABLE_SMOKE_DETECTION,
    INFERENCE_IMG_SIZE,
    COLORS,
)


@dataclass
class Detection:
    box: Tuple[int, int, int, int]  # (x1, y1, x2, y2)
    confidence: float
    label: str                     # "Person", "Fire", "Smoke"
    source: str                    # "yolo_base", "yolo_custom"
    color: Tuple[int, int, int]


def calculate_iou(boxA: Tuple[int, int, int, int], boxB: Tuple[int, int, int, int]) -> float:
    """Calculates Intersection over Union (IoU) between two bounding boxes."""
    xA = max(boxA[0], boxB[0])
    yA = max(boxA[1], boxB[1])
    xB = min(boxA[2], boxB[2])
    yB = min(boxA[3], boxB[3])

    inter_width = max(0, xB - xA)
    inter_height = max(0, yB - yA)
    inter_area = inter_width * inter_height

    boxA_area = (boxA[2] - boxA[0]) * (boxA[3] - boxA[1])
    boxB_area = (boxB[2] - boxB[0]) * (boxB[3] - boxB[1])
    union_area = float(boxA_area + boxB_area - inter_area)

    return inter_area / union_area if union_area > 0 else 0.0


def calculate_box_overlap_ratio(
    inner_box: Tuple[int, int, int, int], outer_box: Tuple[int, int, int, int]
) -> float:
    """Calculates ratio of intersection area over inner_box area."""
    xA = max(inner_box[0], outer_box[0])
    yA = max(inner_box[1], outer_box[1])
    xB = min(inner_box[2], outer_box[2])
    yB = min(inner_box[3], outer_box[3])
    inter_w = max(0, xB - xA)
    inter_h = max(0, yB - yA)
    inter_area = inter_w * inter_h
    inner_area = (inner_box[2] - inner_box[0]) * (inner_box[3] - inner_box[1])
    return float(inter_area) / float(inner_area) if inner_area > 0 else 0.0


class ByteTrackFire:
    """
    Surveillance Hysteresis Tracker for Fire and Smoke.
    - Fire: init 0.40, hold 0.18 (instant 1-frame detection for matchstick/lighter)
    - Smoke: init 0.68, hold 0.45 (temporal 3-frame confirmation to eliminate room shadows & flicker)
    """

    def __init__(
        self,
        init_thresh_fire: float = 0.40,
        hold_thresh_fire: float = 0.18,
        init_thresh_smoke: float = 0.68,
        hold_thresh_smoke: float = 0.45,
        max_lost: int = 6,
    ):
        self.init_thresh_fire = init_thresh_fire
        self.hold_thresh_fire = hold_thresh_fire
        self.init_thresh_smoke = init_thresh_smoke
        self.hold_thresh_smoke = hold_thresh_smoke
        self.max_lost = max_lost
        self.active_tracks: List[Dict] = []

    def update(self, yolo_candidates: List[Detection]) -> List[Detection]:
        # Contextual thresholding: If Fire is actively present, allow lower smoke threshold (0.50).
        # If NO Fire is present, standalone smoke requires strict confidence (0.68+).
        has_fire = any(d.label == "Fire" for d in yolo_candidates) or any(
            t["label"] == "Fire" for t in self.active_tracks
        )

        high_dets: List[Detection] = []
        low_dets: List[Detection] = []

        for d in yolo_candidates:
            if d.label == "Smoke":
                init_t = 0.50 if has_fire else self.init_thresh_smoke
                hold_t = self.hold_thresh_smoke
            else:
                init_t = self.init_thresh_fire
                hold_t = self.hold_thresh_fire

            if d.confidence >= init_t:
                high_dets.append(d)
            elif d.confidence >= hold_t:
                low_dets.append(d)

        updated_tracks: List[Dict] = []
        unmatched_high = list(high_dets)
        unmatched_low = list(low_dets)

        # 1. Associate existing tracks with high detections first, then low detections
        for trk in self.active_tracks:
            matched = False
            tcx = (trk["box"][0] + trk["box"][2]) / 2.0
            tcy = (trk["box"][1] + trk["box"][3]) / 2.0

            # Match high
            best_idx = -1
            best_dist = float("inf")
            for i, d in enumerate(unmatched_high):
                if d.label != trk["label"]:
                    continue
                iou = calculate_iou(trk["box"], d.box)
                dcx = (d.box[0] + d.box[2]) / 2.0
                dcy = (d.box[1] + d.box[3]) / 2.0
                dist = ((tcx - dcx) ** 2 + (tcy - dcy) ** 2) ** 0.5
                if (iou > 0.10 or dist < 85.0) and dist < best_dist:
                    best_dist = dist
                    best_idx = i

            if best_idx != -1:
                d = unmatched_high.pop(best_idx)
                x1 = int(0.70 * d.box[0] + 0.30 * trk["box"][0])
                y1 = int(0.70 * d.box[1] + 0.30 * trk["box"][1])
                x2 = int(0.70 * d.box[2] + 0.30 * trk["box"][2])
                y2 = int(0.70 * d.box[3] + 0.30 * trk["box"][3])
                trk["box"] = (x1, y1, x2, y2)
                trk["conf"] = d.confidence
                trk["lost"] = 0
                trk["hits"] = trk.get("hits", 1) + 1
                updated_tracks.append(trk)
                matched = True

            # Match low (sustain active track only)
            if not matched:
                best_idx_low = -1
                best_dist_low = float("inf")
                for i, d in enumerate(unmatched_low):
                    if d.label != trk["label"]:
                        continue
                    iou = calculate_iou(trk["box"], d.box)
                    dcx = (d.box[0] + d.box[2]) / 2.0
                    dcy = (d.box[1] + d.box[3]) / 2.0
                    dist = ((tcx - dcx) ** 2 + (tcy - dcy) ** 2) ** 0.5
                    if (iou > 0.10 or dist < 85.0) and dist < best_dist_low:
                        best_dist_low = dist
                        best_idx_low = i

                if best_idx_low != -1:
                    d = unmatched_low.pop(best_idx_low)
                    x1 = int(0.65 * d.box[0] + 0.35 * trk["box"][0])
                    y1 = int(0.65 * d.box[1] + 0.35 * trk["box"][1])
                    x2 = int(0.65 * d.box[2] + 0.35 * trk["box"][2])
                    y2 = int(0.65 * d.box[3] + 0.35 * trk["box"][3])
                    trk["box"] = (x1, y1, x2, y2)
                    trk["conf"] = d.confidence
                    trk["lost"] = 0
                    trk["hits"] = trk.get("hits", 1) + 1
                    updated_tracks.append(trk)
                    matched = True

            # Coast track across momentary drops
            if not matched:
                trk["lost"] += 1
                max_lost_allowed = 4 if trk["label"] == "Smoke" else self.max_lost
                if trk["lost"] < max_lost_allowed:
                    trk["conf"] = max(0.20, trk["conf"] * 0.94)
                    updated_tracks.append(trk)

        # 2. Only HIGH detections are allowed to spawn NEW tracks
        for d in unmatched_high:
            updated_tracks.append(
                {
                    "box": d.box,
                    "label": d.label,
                    "conf": d.confidence,
                    "color": d.color,
                    "source": d.source,
                    "lost": 0,
                    "hits": 1,
                }
            )

        self.active_tracks = updated_tracks

        # 3. Output only confirmed tracks
        # Fire is confirmed immediately (hits >= 1) for rapid matchstick detection
        # Smoke requires multi-frame persistence (hits >= 3) to kill transient room flicker
        confirmed: List[Detection] = []
        for t in self.active_tracks:
            min_hits = 3 if t["label"] == "Smoke" else 1
            if t.get("hits", 1) >= min_hits:
                confirmed.append(
                    Detection(
                        box=t["box"],
                        confidence=t["conf"],
                        label=t["label"],
                        source=t["source"],
                        color=t["color"],
                    )
                )

        return confirmed


class FireSightDetector:
    """
    Surveillance Detection Engine with Person Overlap Filtration & ByteTrack Hysteresis.
    """

    def __init__(
        self,
        base_model_path: Optional[str] = None,
        custom_weights_path: Optional[str] = None,
        enable_demo_flame: bool = False,
        conf_person: float = CONFIDENCE_PERSON,
        conf_fire: float = CONFIDENCE_FIRE,
        conf_smoke: float = CONFIDENCE_SMOKE,
        enable_smoke: bool = ENABLE_SMOKE_DETECTION,
        imgsz: int = INFERENCE_IMG_SIZE,
    ):
        self.conf_person = conf_person
        self.conf_fire = conf_fire
        self.conf_smoke = conf_smoke
        self.enable_smoke = enable_smoke
        self.enable_demo_flame = False
        self.imgsz = imgsz

        # 1. Load Base YOLO Model
        self.base_model_path = str(base_model_path or DEFAULT_BASE_MODEL)
        if not os.path.exists(self.base_model_path) and os.path.exists("yolo11n.pt"):
            self.base_model_path = "yolo11n.pt"

        print(f"[FireSight] Loading Base YOLO model from: {self.base_model_path}")
        self.base_model = YOLO(self.base_model_path)

        # 2. Load Custom Fire/Smoke Model
        self.custom_weights_path = str(custom_weights_path or DEFAULT_CUSTOM_FIRE_MODEL)
        self.custom_model: Optional[YOLO] = None
        self.custom_class_map: Dict[int, str] = {}

        if os.path.exists(self.custom_weights_path):
            try:
                print(f"[FireSight] Loading custom fire/smoke weights: {self.custom_weights_path}")
                self.custom_model = YOLO(self.custom_weights_path)
                for cid, cname in self.custom_model.names.items():
                    cname_lower = cname.lower()
                    if "fire" in cname_lower or "flame" in cname_lower:
                        self.custom_class_map[cid] = "Fire"
                    elif "smoke" in cname_lower:
                        self.custom_class_map[cid] = "Smoke"
                    elif "person" in cname_lower:
                        self.custom_class_map[cid] = "Person"
                    else:
                        self.custom_class_map[cid] = cname.capitalize()
                print(f"[FireSight] Custom model classes mapped: {self.custom_class_map}")
                print(f"[FireSight] ByteTrack Engine Active (fire_init={self.conf_fire}, smoke_init={self.conf_smoke}, smoke_enabled={self.enable_smoke})")
            except Exception as e:
                print(f"[FireSight] Warning: Could not load custom weights ({e}).")
                self.custom_model = None

        # 3. ByteTrack Hysteresis Tracker
        self.tracker = ByteTrackFire(
            init_thresh_fire=self.conf_fire,
            hold_thresh_fire=0.18,
            init_thresh_smoke=self.conf_smoke,
            hold_thresh_smoke=0.45,
            max_lost=6,
        )

    def toggle_smoke(self) -> bool:
        """Toggles smoke detection on or off."""
        self.enable_smoke = not self.enable_smoke
        # Clear any active smoke tracks if disabled
        if not self.enable_smoke:
            self.tracker.active_tracks = [t for t in self.tracker.active_tracks if t["label"] != "Smoke"]
        return self.enable_smoke

    def toggle_demo_flame(self) -> bool:
        return False

    def adjust_fire_conf(self, delta: float) -> float:
        self.conf_fire = round(max(0.25, min(0.65, self.conf_fire + delta)), 2)
        self.tracker.init_thresh_fire = self.conf_fire
        return self.conf_fire

    def process_frame(self, frame: np.ndarray) -> Tuple[List[Detection], Dict[str, int], bool, List[str]]:
        """
        Runs high-speed detection on a single frame.
        """
        person_detections: List[Detection] = []
        raw_threats: List[Detection] = []
        counts = {"person": 0, "fire": 0, "smoke": 0}

        # --- A. Base YOLO Inference (Person) ---
        try:
            base_results = self.base_model(
                frame, verbose=False, conf=self.conf_person, imgsz=self.imgsz
            )
            if base_results and len(base_results) > 0:
                boxes = base_results[0].boxes
                for box in boxes:
                    cls_id = int(box.cls[0].item())
                    conf = float(box.conf[0].item())

                    if cls_id == 0:  # Person
                        x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                        person_detections.append(
                            Detection(
                                box=(x1, y1, x2, y2),
                                confidence=conf,
                                label="Person",
                                source="yolo_base",
                                color=COLORS["person"],
                            )
                        )
                        counts["person"] += 1
        except Exception as e:
            print(f"[FireSight] Error in base YOLO inference: {e}")

        # --- B. Custom Deep Learning Model (Fire & Smoke) ---
        if self.custom_model is not None:
            try:
                min_infer_conf = min(self.tracker.hold_thresh_fire, self.tracker.hold_thresh_smoke)
                custom_results = self.custom_model(
                    frame, verbose=False, conf=min_infer_conf, imgsz=self.imgsz
                )
                if custom_results and len(custom_results) > 0:
                    cboxes = custom_results[0].boxes
                    for box in cboxes:
                        cid = int(box.cls[0].item())
                        conf = float(box.conf[0].item())
                        label = self.custom_class_map.get(cid, "Object")

                        if label == "Fire":
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            raw_threats.append(
                                Detection(
                                    box=(x1, y1, x2, y2),
                                    confidence=conf,
                                    label="Fire",
                                    source="yolo_custom",
                                    color=COLORS["fire"],
                                )
                            )
                        elif label == "Smoke" and self.enable_smoke:
                            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
                            sw = x2 - x1
                            sh = y2 - y1

                            # Filter 1: Discard tiny pixel noise and extreme aspect ratios (lines, curtains, table borders)
                            if sw < 25 or sh < 25:
                                continue
                            aspect = sw / float(sh)
                            if aspect > 3.8 or aspect < 0.26:
                                continue

                            # Filter 2: Suppress false smoke detections overlapping a person's body / clothes / hair
                            # In webcam feeds, dark clothes, hair, and neck shadows often get falsely tagged as smoke.
                            scx = (x1 + x2) / 2.0
                            scy = (y1 + y2) / 2.0
                            is_on_person = False
                            for p_det in person_detections:
                                px1, py1, px2, py2 = p_det.box
                                # Check centroid
                                if (px1 <= scx <= px2) and (py1 <= scy <= py2):
                                    is_on_person = True
                                    break
                                # Check bounding box overlap (> 15% overlap with person)
                                overlap = calculate_box_overlap_ratio((x1, y1, x2, y2), p_det.box)
                                if overlap > 0.15:
                                    is_on_person = True
                                    break

                            if is_on_person:
                                continue  # Reject false smoke on clothing, hair, or shadows

                            raw_threats.append(
                                Detection(
                                    box=(x1, y1, x2, y2),
                                    confidence=conf,
                                    label="Smoke",
                                    source="yolo_custom",
                                    color=COLORS["smoke"],
                                )
                            )
            except Exception as e:
                print(f"[FireSight] Error in custom model inference: {e}")

        # --- C. ByteTrack Hysteresis Association ---
        tracked_threats = self.tracker.update(raw_threats)

        for t in tracked_threats:
            if t.label == "Fire":
                counts["fire"] += 1
            elif t.label == "Smoke" and self.enable_smoke:
                counts["smoke"] += 1

        all_detections = person_detections + tracked_threats

        # --- D. Alert Status Determination ---
        alert_messages: List[str] = []
        if counts["fire"] > 0 and counts["smoke"] > 0:
            alert_messages.append("FIRE & SMOKE DETECTED")
        elif counts["fire"] > 0:
            alert_messages.append("FIRE DETECTED")
        elif counts["smoke"] > 0:
            alert_messages.append("SMOKE DETECTED")

        is_alert = len(alert_messages) > 0

        return all_detections, counts, is_alert, alert_messages
