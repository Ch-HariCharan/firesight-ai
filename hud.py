"""
FireSight-AI Heads-Up Display (HUD) Module
Renders sleek, professional CCTV surveillance graphics, bounding boxes,
real-time metrics, status indicators, and alerts.
"""

from datetime import datetime
from typing import Dict, List, Optional, Tuple
import cv2
import numpy as np

from config import COLORS
from detector import Detection


class HUDOverlay:
    """
    Renders high-tech surveillance HUD elements on top of camera frames.
    Features:
    - Bounding boxes with corner accents and confidence badges
    - Semi-transparent top CCTV telemetry bar
    - Dynamic Status Badge (SAFE vs. ALERT: FIRE DETECTED)
    - Real-time FPS, live clock, and object counters
    - Toast notifications for screenshots
    - Flashing perimeter alert strobe during danger states
    """

    def __init__(self):
        self.font = cv2.FONT_HERSHEY_SIMPLEX
        self.font_bold = cv2.FONT_HERSHEY_DUPLEX

    def draw_corner_rect(
        self,
        img: np.ndarray,
        pt1: Tuple[int, int],
        pt2: Tuple[int, int],
        color: Tuple[int, int, int],
        thickness: int = 2,
        corner_len: int = 14,
    ) -> None:
        """Draws bounding rectangle with futuristic CCTV corner accents."""
        x1, y1 = pt1
        x2, y2 = pt2

        # Main bounding box outline
        cv2.rectangle(img, (x1, y1), (x2, y2), color, 1, cv2.LINE_AA)

        # Dynamic corner accent length based on box size
        c_len = min(corner_len, max(6, int(min(x2 - x1, y2 - y1) * 0.2)))

        # Top-Left corner
        cv2.line(img, (x1, y1), (x1 + c_len, y1), color, thickness, cv2.LINE_AA)
        cv2.line(img, (x1, y1), (x1, y1 + c_len), color, thickness, cv2.LINE_AA)

        # Top-Right corner
        cv2.line(img, (x2, y1), (x2 - c_len, y1), color, thickness, cv2.LINE_AA)
        cv2.line(img, (x2, y1), (x2, y1 + c_len), color, thickness, cv2.LINE_AA)

        # Bottom-Left corner
        cv2.line(img, (x1, y2), (x1 + c_len, y2), color, thickness, cv2.LINE_AA)
        cv2.line(img, (x1, y2), (x1, y2 - c_len), color, thickness, cv2.LINE_AA)

        # Bottom-Right corner
        cv2.line(img, (x2, y2), (x2 - c_len, y2), color, thickness, cv2.LINE_AA)
        cv2.line(img, (x2, y2), (x2, y2 - c_len), color, thickness, cv2.LINE_AA)

    def draw_detections(self, frame: np.ndarray, detections: List[Detection]) -> None:
        """Draws all detection bounding boxes with confidence labels."""
        for det in detections:
            x1, y1, x2, y2 = det.box
            color = det.color
            conf_pct = int(round(det.confidence * 100))
            label_text = f"{det.label}: {conf_pct}%"

            # Draw stylized corner-accented box
            self.draw_corner_rect(frame, (x1, y1), (x2, y2), color, thickness=2)

            # Calculate label text metrics
            font_scale = 0.52
            text_thickness = 1
            (tw, th), baseline = cv2.getTextSize(
                label_text, self.font, font_scale, text_thickness
            )

            # Label badge positioning
            badge_h = th + baseline + 8
            badge_w = tw + 12

            # Place above box if room, otherwise inside
            if y1 - badge_h >= 50:  # Avoid colliding with top HUD bar
                by1 = y1 - badge_h
                by2 = y1
            else:
                by1 = y1
                by2 = y1 + badge_h

            bx1 = x1
            bx2 = min(frame.shape[1] - 1, x1 + badge_w)

            # Draw filled pill background
            cv2.rectangle(frame, (bx1, by1), (bx2, by2), color, -1)

            # Draw text (Black text on bright color, White text on dark)
            text_color = (0, 0, 0) if (color[0] + color[1] + color[2] > 380) else (255, 255, 255)
            cv2.putText(
                frame,
                label_text,
                (bx1 + 6, by2 - baseline - 3),
                self.font_bold,
                font_scale,
                text_color,
                text_thickness,
                cv2.LINE_AA,
            )

    def draw_hud(
        self,
        frame: np.ndarray,
        fps: float,
        is_alert: bool,
        alert_messages: List[str],
        counts: Dict[str, int],
        demo_active: bool,
        toast_message: Optional[str] = None,
        frame_idx: int = 0,
        audio_muted: bool = False,
        smoke_enabled: bool = True,
    ) -> np.ndarray:
        """
        Overlays the full surveillance HUD onto the frame.
        """
        h, w = frame.shape[:2]

        # 1. Alert perimeter strobe when in danger state
        if is_alert:
            # Pulsing intensity based on frame count
            pulse = (frame_idx // 8) % 2 == 0
            border_color = COLORS["alert_red"] if pulse else (0, 0, 160)
            cv2.rectangle(frame, (0, 0), (w - 1, h - 1), border_color, 4)

        # 2. Semi-transparent Top Header Bar
        overlay = frame.copy()
        top_bar_h = 52
        cv2.rectangle(overlay, (0, 0), (w, top_bar_h), COLORS["hud_dark"], -1)
        # Apply 75% opacity blending
        cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

        # A. Left Header: System Title & Live indicator
        # Pulsing green dot
        pulse_live = (frame_idx // 15) % 2 == 0
        dot_color = (0, 255, 0) if pulse_live else (0, 180, 0)
        cv2.circle(frame, (20, 26), 6, dot_color, -1, cv2.LINE_AA)

        cv2.putText(
            frame,
            "FIRESIGHT-AI",
            (36, 32),
            self.font_bold,
            0.65,
            COLORS["text_white"],
            2,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame,
            "| SURVEILLANCE",
            (175, 31),
            self.font,
            0.50,
            COLORS["text_gray"],
            1,
            cv2.LINE_AA,
        )

        # B. Center: Status Indicator (SAFE vs ALERT)
        status_text = "SAFE" if not is_alert else (alert_messages[0] if alert_messages else "ALERT: FIRE DETECTED")
        status_bg = COLORS["alert_red"] if is_alert else COLORS["safe_green"]

        (stw, sth), sbase = cv2.getTextSize(status_text, self.font_bold, 0.55, 2)
        sbx1 = (w // 2) - (stw // 2) - 14
        sby1 = 10
        sbx2 = sbx1 + stw + 28
        sby2 = 42

        # Draw status badge with slight rounded look
        cv2.rectangle(frame, (sbx1, sby1), (sbx2, sby2), status_bg, -1)
        cv2.rectangle(frame, (sbx1, sby1), (sbx2, sby2), (255, 255, 255), 1, cv2.LINE_AA)

        cv2.putText(
            frame,
            status_text,
            (sbx1 + 14, sby2 - 10),
            self.font_bold,
            0.55,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        # C. Right Header: FPS & Counts
        fps_text = f"FPS: {fps:.1f}"
        (fw, fh), _ = cv2.getTextSize(fps_text, self.font, 0.52, 1)
        cv2.putText(
            frame,
            fps_text,
            (w - fw - 20, 31),
            self.font_bold,
            0.52,
            COLORS["accent_gold"],
            1,
            cv2.LINE_AA,
        )

        # 3. Secondary Metrics Strip (Below Top Bar)
        strip_y = 78
        overlay_sub = frame.copy()
        cv2.rectangle(overlay_sub, (12, 58), (w - 12, 88), (24, 24, 24), -1)
        cv2.addWeighted(overlay_sub, 0.65, frame, 0.35, 0, frame)

        # Render Counts with colored dots
        smoke_count_str = str(counts.get("smoke", 0)) if smoke_enabled else "OFF"
        smoke_dot_col = COLORS["smoke"] if smoke_enabled else (90, 90, 90)

        metrics = [
            ("PERSONS", str(counts.get("person", 0)), COLORS["person"]),
            ("FIRE", str(counts.get("fire", 0)), COLORS["fire"]),
            ("SMOKE", smoke_count_str, smoke_dot_col),
        ]

        cur_x = 26
        for name, val_str, dot_col in metrics:
            # Color dot
            cv2.circle(frame, (cur_x, strip_y - 5), 4, dot_col, -1, cv2.LINE_AA)
            m_str = f"{name}: {val_str}"
            text_col = (240, 240, 240) if (name != "SMOKE" or smoke_enabled) else (140, 140, 140)
            cv2.putText(
                frame,
                m_str,
                (cur_x + 10, strip_y),
                self.font_bold,
                0.46,
                text_col,
                1,
                cv2.LINE_AA,
            )
            (mw, _), _ = cv2.getTextSize(m_str, self.font_bold, 0.46, 1)
            cur_x += mw + 30

        # Mode status tag on the right of the metrics strip
        if demo_active:
            mode_text = "DEMO FLAME: ON"
            mode_color = (0, 220, 220)
        else:
            mode_text = "AI YOLO: ACTIVE"
            mode_color = (80, 220, 100)

        (motw, _), _ = cv2.getTextSize(mode_text, self.font, 0.44, 1)
        cv2.putText(
            frame,
            mode_text,
            (w - motw - 26, strip_y),
            self.font,
            0.44,
            mode_color,
            1,
            cv2.LINE_AA,
        )

        # 4. Bottom Footer Bar: Controls & Timestamp
        footer_h = 36
        footer_y = h - footer_h
        overlay_foot = frame.copy()
        cv2.rectangle(overlay_foot, (0, footer_y), (w, h), COLORS["hud_dark"], -1)
        cv2.addWeighted(overlay_foot, 0.75, frame, 0.25, 0, frame)

        # Controls hint
        sound_tag = "[OFF]" if audio_muted else "[ON]"
        smoke_tag = "[ON]" if smoke_enabled else "[OFF]"
        controls_hint = f"[Q] Exit | [S] Save | [K] Smoke {smoke_tag} | [M] Sound {sound_tag} | [+/-] Sensitivity"
        cv2.putText(
            frame,
            controls_hint,
            (18, h - 12),
            self.font,
            0.44,
            COLORS["text_gray"],
            1,
            cv2.LINE_AA,
        )

        # Timestamp
        time_str = datetime.now().strftime("%Y-%m-%d  %H:%M:%S")
        (tsw, _), _ = cv2.getTextSize(time_str, self.font, 0.45, 1)
        cv2.putText(
            frame,
            time_str,
            (w - tsw - 18, h - 12),
            self.font,
            0.45,
            COLORS["text_white"],
            1,
            cv2.LINE_AA,
        )

        # 5. Toast Notification (e.g. Screenshot Saved)
        if toast_message:
            (tw, th), tbase = cv2.getTextSize(toast_message, self.font_bold, 0.52, 1)
            tx1 = (w // 2) - (tw // 2) - 16
            ty1 = h - 85
            tx2 = tx1 + tw + 32
            ty2 = ty1 + th + 18

            # Green toast badge
            cv2.rectangle(frame, (tx1, ty1), (tx2, ty2), (30, 150, 40), -1)
            cv2.rectangle(frame, (tx1, ty1), (tx2, ty2), (255, 255, 255), 1, cv2.LINE_AA)
            cv2.putText(
                frame,
                toast_message,
                (tx1 + 16, ty2 - tbase - 4),
                self.font_bold,
                0.52,
                (255, 255, 255),
                1,
                cv2.LINE_AA,
            )

        return frame
