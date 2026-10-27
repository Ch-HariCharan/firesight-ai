"""
FireSight-AI: Vision Node Configuration
Defines camera settings, model paths, DVR parameters, and backend webhook URLs.
"""

from pathlib import Path
import os

VISION_DIR = Path(__file__).resolve().parent
ROOT_DIR = VISION_DIR.parent
WEIGHTS_DIR = ROOT_DIR / "weights"
INCIDENTS_DIR = VISION_DIR / "incidents"

# Model Paths
DEFAULT_BASE_MODEL = WEIGHTS_DIR / "yolo11n.pt"
DEFAULT_CUSTOM_MODEL = WEIGHTS_DIR / "fire_smoke_yolo11.pt"

# Camera Settings
CAMERA_INDEX = os.getenv("CAMERA_INDEX", "0")
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
FPS_TARGET = 30
INFERENCE_SIZE = 480

# Pre-Roll DVR Settings
DVR_BUFFER_MAX_FRAMES = 300  # 300 frames = ~10 seconds at 30 FPS
INCIDENT_OUTPUT_FPS = 30

# Detection & Demo Heuristic Settings
CONFIDENCE_PERSON = 0.45
CONFIDENCE_FIRE = 0.40
ENABLE_DEMO_FLAME = True      # Demo heuristic fallback for lighters/matches

# Color heuristic for Demo Flame (HSV ranges for bright yellow/orange cores)
DEMO_FLAME_HSV_LOWER = (0, 110, 190)
DEMO_FLAME_HSV_UPPER = (28, 255, 255)
DEMO_FLAME_MIN_AREA = 35
DEMO_FLAME_MAX_AREA = 7500

# Backend Webhook Integration
BACKEND_HOST = os.getenv("BACKEND_HOST", "http://localhost:8000")
ALERT_WEBHOOK_URL = f"{BACKEND_HOST}/alerts"
ALERT_COOLDOWN_SECONDS = 5.0  # Prevent spamming the backend

# Local MJPEG Streaming Server
STREAM_HOST = "0.0.0.0"
STREAM_PORT = 8001
