"""
FireSight-AI: Cloud / Local API Backend Configuration
Central coordinator settings for the Dead Man's Switch, Twilio integration,
and Vision Node streaming proxies.
"""

from pathlib import Path
import os

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
STATIC_DIR = BACKEND_DIR / "static"
ALERTS_DIR = STATIC_DIR / "alerts"
INCIDENTS_DIR = STATIC_DIR / "incidents"

# Server Settings
BACKEND_HOST = os.getenv("HOST", "0.0.0.0")
BACKEND_PORT = int(os.getenv("PORT", 8000))

# Vision Node Target (Stream Ingestion)
VISION_NODE_STREAM_URL = os.getenv("VISION_NODE_STREAM_URL", "http://localhost:8001/stream")
VISION_NODE_SNAPSHOT_URL = os.getenv("VISION_NODE_SNAPSHOT_URL", "http://localhost:8001/snapshot")

# Dead Man's Switch Escalation Settings
DEAD_MAN_SWITCH_TIMEOUT = 60  # 60 Seconds countdown to auto-dispatch
HEARTBEAT_INTERVAL = 1.0     # Broadcast interval for active countdowns

# Twilio Emergency Dispatch Credentials
# (If not provided, TwilioService runs in Simulation/Demo Mode)
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_FROM_NUMBER = os.getenv("TWILIO_FROM_NUMBER", "+15005550006")
EMERGENCY_DISPATCH_PHONE = os.getenv("EMERGENCY_DISPATCH_PHONE", "+18005550199")
EMERGENCY_DISPATCH_FACILITY = os.getenv("EMERGENCY_DISPATCH_FACILITY", "Metro Emergency Services (911 Dispatch)")

# Ensure storage directories exist
ALERTS_DIR.mkdir(parents=True, exist_ok=True)
INCIDENTS_DIR.mkdir(parents=True, exist_ok=True)
