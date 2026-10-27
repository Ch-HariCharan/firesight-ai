"""
FireSight-AI Synthetic Mock Camera Feed
Provides a realistic synthetic video stream for testing and evaluation
when a physical webcam is unavailable or in use by another application.
"""

import math
import time
import cv2
import numpy as np


class MockCameraStream:
    """
    Simulates a 30 FPS surveillance camera feed with:
    - Office/hallway background with realistic perspective
    - A person walking across the scene
    - A lighter flame periodically igniting to trigger fire detection
    """

    def __init__(self, width: int = 1280, height: int = 720, fps: int = 30):
        self.width = width
        self.height = height
        self.fps = fps
        self.frame_time = 1.0 / fps
        self.start_time = time.time()
        self.frame_idx = 0

    def isOpened(self) -> bool:
        return True

    def read(self):
        self.frame_idx += 1
        t = self.frame_idx / float(self.fps)

        # 1. Base Room Atmosphere (CCTV Room with wall & floor)
        frame = np.full((self.height, self.width, 3), (45, 45, 50), dtype=np.uint8)

        # Floor horizon
        horizon_y = int(self.height * 0.65)
        frame[horizon_y:, :] = (70, 70, 75)
        # Perspective floor grid lines
        for x in range(0, self.width, 160):
            cv2.line(frame, (x, horizon_y), (int(x * 1.4) - 200, self.height), (90, 90, 95), 1)
        cv2.line(frame, (0, horizon_y), (self.width, horizon_y), (100, 100, 105), 2)

        # 2. Simulated Person (stick-figure style with head, torso, limbs)
        # Person moves horizontally across the room
        person_x = int(self.width * 0.35 + 180 * math.sin(t * 0.8))
        person_y = int(horizon_y - 120)

        # Head
        cv2.circle(frame, (person_x, person_y - 80), 22, (200, 175, 150), -1)
        # Torso (Jacket)
        cv2.rectangle(
            frame,
            (person_x - 28, person_y - 58),
            (person_x + 28, person_y + 40),
            (40, 60, 120),
            -1,
        )
        # Legs
        cv2.line(frame, (person_x - 14, person_y + 40), (person_x - 18, person_y + 110), (30, 30, 35), 8)
        cv2.line(frame, (person_x + 14, person_y + 40), (person_x + 18, person_y + 110), (30, 30, 35), 8)
        # Arms
        cv2.line(frame, (person_x - 28, person_y - 50), (person_x - 45, person_y - 10), (200, 175, 150), 6)
        cv2.line(frame, (person_x + 28, person_y - 50), (person_x + 45, person_y - 10), (200, 175, 150), 6)

        # 3. Simulated Flame (Flickering Lighter Flame)
        # Flame appears in cycles: 4 seconds OFF, 4 seconds ON
        flame_active = (int(t) % 8) >= 4
        if flame_active:
            # Flame position
            fx = int(self.width * 0.65)
            fy = int(horizon_y - 30)

            # Lighter body
            cv2.rectangle(frame, (fx - 12, fy + 20), (fx + 12, fy + 80), (180, 50, 40), -1)
            cv2.rectangle(frame, (fx - 8, fy + 5), (fx + 8, fy + 20), (140, 140, 145), -1)

            # Flame flicker modulation
            flicker_r = int(18 + 5 * math.sin(t * 25))
            flicker_h = int(32 + 8 * math.cos(t * 30))

            # Outer orange-red flame halo
            cv2.ellipse(frame, (fx, fy), (flicker_r, flicker_h), 0, 0, 360, (0, 90, 255), -1)
            # Inner bright yellow flame
            cv2.ellipse(frame, (fx, fy + 4), (int(flicker_r * 0.6), int(flicker_h * 0.65)), 0, 0, 360, (0, 200, 255), -1)
            # Hot white-yellow core
            cv2.ellipse(frame, (fx, fy + 8), (int(flicker_r * 0.3), int(flicker_h * 0.35)), 0, 0, 360, (180, 255, 255), -1)

        # CCTV camera sensor grain simulation
        noise = np.random.randint(-4, 5, frame.shape, dtype=np.int16)
        frame = np.clip(frame.astype(np.int16) + noise, 0, 255).astype(np.uint8)

        # Throttle to simulate 30 FPS
        time.sleep(max(0.001, self.frame_time - 0.005))

        return True, frame

    def release(self):
        pass
