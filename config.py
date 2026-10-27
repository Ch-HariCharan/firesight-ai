"""
FireSight-AI Configuration Module
Defines default settings, model paths, color palettes, and thresholds.
"""

from pathlib import Path

# Base Paths
PROJECT_ROOT = Path(__file__).resolve().parent
WEIGHTS_DIR = PROJECT_ROOT / "weights"
ALERTS_DIR = PROJECT_ROOT / "alerts"

# Default Model Paths
DEFAULT_BASE_MODEL = WEIGHTS_DIR / "yolo11n.pt"
DEFAULT_CUSTOM_FIRE_MODEL = WEIGHTS_DIR / "fire_smoke_yolo11.pt"

# Camera Settings
DEFAULT_CAMERA_INDEX = 0
DEFAULT_FRAME_WIDTH = 1280
DEFAULT_FRAME_HEIGHT = 720
CAMERA_FPS_TARGET = 30

# Inference Performance
INFERENCE_IMG_SIZE = 480      # Fast 480px inference (2x faster than 640px on CPU)

# Detection Confidence Thresholds
CONFIDENCE_PERSON = 0.45
CONFIDENCE_FIRE = 0.40        # High acquisition threshold (blocks all room noise)
CONFIDENCE_SMOKE = 0.68       # Ultra-high precision threshold (rejects clothes, shadows, curtains)
CONFIDENCE_HEURISTIC_FLAME = 0.80
FIRE_TRACK_PERSISTENCE_FRAMES = 5  # Crisp 5-frame persistence (~0.2s) without ghost boxes
ENABLE_SMOKE_DETECTION = True # Live toggleable via Web Dashboard or 'K' key

# Demo Flame Heuristic Settings (Flick-a-lighter fallback)
DEMO_FLAME_DEFAULT_ENABLED = True
FLAME_MIN_AREA = 40          # Minimum contour pixel area
FLAME_MAX_AREA = 6500        # Maximum contour area (prevents full walls/tables/desks)
FLAME_MAX_AREA_RATIO = 0.04  # Max 4% of screen area (flames are localized)
FLAME_MIN_CORE_BRIGHTNESS = 225  # Blazing hot core brightness floor in V channel
FLAME_MIN_CORE_R = 215       # Minimum Red channel for incandescent core
FLAME_MIN_CORE_PIXELS = 10   # Minimum number of blazing core pixels required
FLAME_MIN_CORE_RATIO = 0.03  # Minimum 3% of contour must be blazing core

# BGR Color Palette for HUD and Bounding Boxes
COLORS = {
    "person": (255, 190, 0),      # Neon Cyan / Electric Blue
    "fire": (0, 69, 255),         # High-vis Flame Orange/Red
    "smoke": (175, 175, 175),     # Slate Gray
    "unknown": (0, 255, 255),     # Yellow
    
    # UI / HUD Theme
    "safe_green": (40, 180, 50),
    "alert_red": (30, 30, 230),
    "hud_dark": (18, 18, 18),
    "text_white": (250, 250, 250),
    "text_gray": (180, 180, 180),
    "accent_gold": (0, 215, 255),
}

# Alert System Settings
ENABLE_AUDIO_ALERT = True
AUDIO_ALERT_FREQUENCY_HZ = 1200
AUDIO_ALERT_DURATION_MS = 200
AUDIO_COOLDOWN_SECONDS = 1.5

# Snapshot Settings
AUTO_SAVE_ON_ALERT = False
AUTO_SAVE_COOLDOWN_SECONDS = 5.0
SNAPSHOT_MESSAGE_DURATION = 2.5  # Seconds to show on-screen confirmation banner
