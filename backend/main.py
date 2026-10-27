"""
FireSight-AI: Tier 2 - Central API Backend (FastAPI)
Routes live video streams, processes alert webhooks, coordinates the
60-second Dead Man's Switch escalation timer, and triggers Twilio emergency dispatch.
"""

from datetime import datetime
import os
import shutil
import sys
import uuid

# Ensure root workspace is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.config import (
    ALERTS_DIR,
    BACKEND_HOST,
    BACKEND_PORT,
    STATIC_DIR,
)
from backend.models import (
    AlertWebhookResponse,
    IncidentRecord,
    OverrideResponse,
    SystemStatusResponse,
)
from backend.services.dms_manager import DeadManSwitchManager
from backend.services.stream_proxy import proxy_mjpeg_stream
from backend.services.twilio_service import TwilioEmergencyService

# Initialize FastAPI App
app = FastAPI(
    title="FireSight-AI Central API Gateway",
    description="Autonomous Fire Detection, Dead Man's Switch Escalation, and Emergency Dispatch Hub",
    version="2.0.0",
)

# Enable CORS for Mobile App (Expo/React Native) and Web Dashboards
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Static Files (for incident snapshot image hosting)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

# Initialize Services
twilio_service = TwilioEmergencyService()
dms_manager = DeadManSwitchManager(twilio_service=twilio_service)


@app.get("/")
def root():
    return {
        "service": "FireSight-AI Central Backend",
        "status": "ONLINE",
        "dms_state": dms_manager.status,
        "countdown_seconds": dms_manager.countdown_seconds,
        "endpoints": {
            "stream": "/stream",
            "alerts": "/alerts (POST)",
            "status": "/api/status",
            "cancel": "/api/cancel (POST)",
            "dispatch": "/api/dispatch (POST)",
            "incidents": "/api/incidents",
            "websocket": "/ws",
        },
    }


# =====================================================================
# 1. LIVE VIDEO STREAM ROUTING
# =====================================================================
@app.get("/stream")
async def video_stream():
    """
    Returns a multipart/x-mixed-replace StreamingResponse.
    Proxies live annotated video from the Vision Node to mobile and web viewers.
    """
    return StreamingResponse(
        proxy_mjpeg_stream(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


# =====================================================================
# 2. ALERT WEBHOOK INGESTION (From Vision Node)
# =====================================================================
@app.post("/alerts", response_model=AlertWebhookResponse)
async def receive_alert(
    snapshot: UploadFile = File(...),
    person_count: int = Form(0),
    threat_type: str = Form("FIRE"),
    confidence: float = Form(0.90),
    timestamp: str = Form(""),
):
    """
    Receives fire detection payload from Vision Node:
    - Saves snapshot image to static/alerts/
    - Starts the 60-Second Dead Man's Switch escalation countdown
    """
    # 1. Save Snapshot Image
    snapshot_filename = f"alert_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.jpg"
    snapshot_path = ALERTS_DIR / snapshot_filename

    try:
        with open(snapshot_path, "wb") as buffer:
            shutil.copyfileobj(snapshot.file, buffer)
        snapshot_url = f"/static/alerts/{snapshot_filename}"
    except Exception as e:
        print(f"[Backend] Error saving snapshot file: {e}")
        snapshot_url = None

    # 2. Engage Dead Man's Switch
    engaged = await dms_manager.trigger_fire_alert(
        threat_type=threat_type,
        person_count=person_count,
        confidence=confidence,
        snapshot_url=snapshot_url,
    )

    return AlertWebhookResponse(
        success=True,
        status=dms_manager.status,
        message="Dead Man's Switch Engaged! Auto-dispatch in 60s unless operator disarms." if engaged else "Alert received and updated.",
        countdown_seconds=dms_manager.countdown_seconds,
        snapshot_url=snapshot_url,
    )


# =====================================================================
# 3. DEAD MAN'S SWITCH CONTROLS & STATUS
# =====================================================================
@app.get("/api/status", response_model=SystemStatusResponse)
async def get_system_status():
    """Returns current threat level, countdown seconds, and active alert telemetry."""
    return dms_manager.get_status()


@app.post("/api/cancel", response_model=OverrideResponse)
@app.post("/alerts/cancel", response_model=OverrideResponse)
async def cancel_dead_man_switch():
    """
    Disarms the Dead Man's Switch (operator declared False Alarm).
    Aborts the countdown and resets status to SAFE.
    """
    await dms_manager.cancel_switch(reason="Operator Manual False Alarm Override")
    return OverrideResponse(
        success=True,
        status=dms_manager.status,
        message="Dead Man's Switch Disarmed. Emergency response stood down.",
    )


@app.post("/api/dispatch", response_model=OverrideResponse)
@app.post("/alerts/dispatch", response_model=OverrideResponse)
async def manual_dispatch_now():
    """
    Manual Emergency Dispatch Override.
    Bypasses remaining countdown and immediately triggers Twilio emergency dispatch.
    """
    await dms_manager.manual_dispatch_override()
    return OverrideResponse(
        success=True,
        status=dms_manager.status,
        message="Emergency Services Dispatched immediately via manual operator override.",
    )


@app.get("/api/incidents")
async def get_incidents():
    """Returns list of chronological incident records."""
    return {"incidents": dms_manager.incidents}


# =====================================================================
# 4. REAL-TIME WEBSOCKET FEED (For Mobile App / Web Clients)
# =====================================================================
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """
    Pushes real-time countdown, status, and threat updates to Mobile/Web clients.
    """
    await websocket.accept()

    # Send immediate state on connect
    await websocket.send_json(dms_manager.get_status().model_dump())

    async def listener(payload: dict):
        try:
            await websocket.send_json(payload)
        except Exception:
            pass

    dms_manager.register_listener(listener)

    try:
        while True:
            # Keep socket alive and receive client heartbeats or commands
            data = await websocket.receive_text()
            if data == "ping":
                await websocket.send_text("pong")
            elif data == "cancel":
                await dms_manager.cancel_switch()
            elif data == "dispatch":
                await dms_manager.manual_dispatch_override()
    except WebSocketDisconnect:
        dms_manager.unregister_listener(listener)
    except Exception:
        dms_manager.unregister_listener(listener)


if __name__ == "__main__":
    import uvicorn
    print("=" * 65)
    print("      FIRESIGHT-AI | TIER 2: CENTRAL API GATEWAY")
    print("=" * 65)
    print(f" API Server:    http://{BACKEND_HOST}:{BACKEND_PORT}")
    print(f" Video Stream:  http://{BACKEND_HOST}:{BACKEND_PORT}/stream")
    print(f" Alert Webhook: http://{BACKEND_HOST}:{BACKEND_PORT}/alerts")
    print(f" WebSocket Hub: ws://{BACKEND_HOST}:{BACKEND_PORT}/ws")
    print("=" * 65 + "\n")
    uvicorn.run("backend.main:app", host=BACKEND_HOST, port=BACKEND_PORT, reload=False)
