"""
FireSight-AI: Mobile Prototype FastAPI Backend Gateway
Acts as the central communication hub between the AI Computer Vision engine and Mobile App:
- Manages CCTV stream routing and dynamic camera switching (/set_camera).
- Streams real-time annotated video with AI bounding boxes (/stream).
- Pushes live anomaly alerts over WebSockets (/alerts).
- Handles emergency dispatch SOS requests (/dispatch).
"""

import asyncio
from datetime import datetime
import os
import socket
import sys
from typing import Optional
import uuid

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from pydantic import BaseModel, Field

# Ensure local backend modules are importable
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))
from vision import VideoProcessor

# Initialize FastAPI App
app = FastAPI(
    title="FireSight-AI Mobile Gateway",
    description="Autonomous CCTV Fire Surveillance & Mobile Emergency Dispatch Gateway",
    version="1.0.0",
)

# Enable CORS for React Native Expo & Mobile Web connections
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize Video Processor (defaults to Device 0 with fallback)
video_processor = VideoProcessor(camera_source="0")

# Connected WebSocket clients set
connected_websockets = set()


# Pydantic Schemas
class CameraConfigRequest(BaseModel):
    camera_url: str = Field(..., description="IP stream URL (RTSP/HTTP) or '0' for webcam")


class DispatchRequest(BaseModel):
    address: str = Field(
        default="123 Main St, Apartment 4B",
        description="Physical facility address for emergency dispatch",
    )
    threat_details: Optional[str] = Field(
        default=None, description="Optional description of detected hazard"
    )


def get_local_ip() -> str:
    """Detects laptop's local network IP for physical phone connections."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


# Bridge VideoProcessor alert broadcasts to FastAPI async event loop
loop: Optional[asyncio.AbstractEventLoop] = None


def on_vision_alert(payload: dict):
    """Callback executed by VideoProcessor background thread upon threat event."""
    global loop
    if loop and loop.is_running():
        asyncio.run_coroutine_threadsafe(broadcast_alert_to_clients(payload), loop)


async def broadcast_alert_to_clients(payload: dict):
    """Broadcasts JSON alert payload to all connected mobile app WebSockets."""
    disconnected = set()
    for ws in list(connected_websockets):
        try:
            await ws.send_json(payload)
        except Exception:
            disconnected.add(ws)

    for ws in disconnected:
        connected_websockets.discard(ws)


# Register vision alert hook
video_processor.register_alert_listener(on_vision_alert)


@app.on_event("startup")
async def startup_event():
    global loop
    loop = asyncio.get_running_loop()


# =====================================================================
# 1. CAMERA CONFIGURATION ENDPOINT
# =====================================================================
@app.post("/set_camera")
def set_camera(config: CameraConfigRequest):
    """
    Accepts an IP CCTV stream URL (e.g., rtsp://... or http://...) or '0'.
    Switches the vision processor feed dynamically with seamless webcam fallback.
    """
    source = config.camera_url.strip()
    result = video_processor.set_camera(source)
    return {
        "success": result["success"],
        "message": result["message"],
        "active_source": result["active_source"],
        "source_type": result["source_type"],
        "is_fallback": result.get("is_fallback", False),
    }


# =====================================================================
# 2. LIVE MJPEG VIDEO STREAM ENDPOINT
# =====================================================================
@app.get("/stream")
def video_stream():
    """
    Returns a multipart/x-mixed-replace StreamingResponse serving
    real-time video frames with drawn AI bounding boxes and HUD metrics.
    """
    headers = {
        "Cache-Control": "no-cache, no-store, must-revalidate",
        "Pragma": "no-cache",
        "Expires": "0",
    }
    return StreamingResponse(
        video_processor.generate_mjpeg(),
        media_type="multipart/x-mixed-replace; boundary=frame",
        headers=headers,
    )


# =====================================================================
# 3. REAL-TIME WEBSOCKET ALERT STREAM
# =====================================================================
@app.websocket("/alerts")
async def websocket_alerts(websocket: WebSocket):
    """
    Streams live alert JSON payloads to the mobile app whenever
    Fire, Smoke, or Demo Lighter flames are detected.
    """
    await websocket.accept()
    connected_websockets.add(websocket)

    # Send current immediate state on connection
    try:
        await websocket.send_json(video_processor.get_status())
    except Exception:
        pass

    try:
        while True:
            # Keep connection alive & handle incoming pings from mobile
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        connected_websockets.discard(websocket)
    except Exception:
        connected_websockets.discard(websocket)


# =====================================================================
# 4. EMERGENCY DISPATCH SOS ENDPOINT
# =====================================================================
@app.post("/dispatch")
def dispatch_emergency(request: DispatchRequest):
    """
    High-priority SOS endpoint called by the mobile app's
    'DISPATCH FIRE STATION' button.
    """
    address = request.address.strip()
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    dispatch_id = f"FS-SOS-{uuid.uuid4().hex[:6].upper()}"

    # Print high-visibility emergency dispatch warning in server console
    print("\n" + "=" * 65)
    print("      [MOCK DISPATCH] 🚨 EMERGENCY SERVICES NOTIFIED 🚨")
    print("=" * 65)
    print(f" Dispatch ID:       {dispatch_id}")
    print(f" Target Facility:   {address}")
    print(f" Timestamp:         {now_str}")
    print(f" Active Source:     {video_processor.active_source}")
    print(f" People Present:    {video_processor.person_count}")
    print(" Status:            FIRST RESPONDERS DEPLOYED TO PREMISES")
    print("=" * 65 + "\n")

    return {
        "success": True,
        "dispatch_id": dispatch_id,
        "message": f"Fire station notified. Emergency units dispatched to: {address}",
        "address": address,
        "timestamp": now_str,
    }


# =====================================================================
# 5. SYSTEM STATUS TELEMETRY
# =====================================================================
@app.get("/status")
def get_system_status():
    """Returns real-time status and detection metrics."""
    return video_processor.get_status()


@app.get("/")
def root():
    return {
        "system": "FireSight-AI Mobile Gateway",
        "status": "ONLINE",
        "active_source": video_processor.active_source,
        "endpoints": {
            "set_camera": "POST /set_camera",
            "stream": "GET /stream",
            "alerts": "WS /alerts",
            "dispatch": "POST /dispatch",
            "status": "GET /status",
        },
    }


if __name__ == "__main__":
    import uvicorn

    lan_ip = get_local_ip()
    port = 8000

    print("=" * 68)
    print("         FIRESIGHT-AI : MOBILE GATEWAY SERVER")
    print("=" * 68)
    print(f"  Local Host:         http://localhost:{port}")
    print(f"  LAN Network IP:     http://{lan_ip}:{port}")
    print(f"  Live Video Stream:  http://{lan_ip}:{port}/stream")
    print(f"  Alerts WebSocket:   ws://{lan_ip}:{port}/alerts")
    print(f"  Emergency Dispatch: POST http://{lan_ip}:{port}/dispatch")
    print("=" * 68)
    print(f"  Use 'http://{lan_ip}:{port}' in your React Native Mobile App!")
    print("=" * 68 + "\n")

    uvicorn.run("main:app", host="0.0.0.0", port=port, reload=False)
