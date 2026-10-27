# 🔥 FireSight-AI: Autonomous Fire Detection & Crisis Management System

**FireSight-AI** is an enterprise-grade, 3-tier crisis management ecosystem designed for real-time fire detection, human occupancy risk assessment, autonomous Dead Man's Switch escalation, and emergency dispatch.

---

## 🏛️ System Architecture

```
┌─────────────────────────────────┐
│     TIER 1: AI VISION NODE      │
│  (Python, OpenCV, YOLO11)       │
│  • Person Detection (COCO)      │
│  • Fire & Demo Flame Heuristics │
│  • 10s Rolling DVR Buffer       │
│  • MJPEG Streamer (:8001)       │
└────────────────┬────────────────┘
                 │
                 │ 1. POST /alerts (Snapshot + Occupant count)
                 │ 2. GET /stream (Live MJPEG Proxy)
                 ▼
┌─────────────────────────────────┐
│     TIER 2: API GATEWAY         │
│  (FastAPI, Uvicorn, WebSockets) │
│  • Stream Distribution (:8000)  │
│  • 60s Dead Man's Switch Engine │
│  • Twilio 911 SMS & Voice Calls │
│  • Incident Storage & Telemetry │
└────────────────┬────────────────┘
                 │
                 │ 1. WebSocket Live Telemetry (/ws)
                 │ 2. Disarm / Manual Override (/api/cancel, /api/dispatch)
                 │ 3. Live CCTV Video Stream (/stream)
                 ▼
┌─────────────────────────────────┐
│     TIER 3: CRISIS MOBILE APP   │
│  (React Native / Expo)          │
│  • Live CCTV Video Player       │
│  • 60s Countdown Crisis Card    │
│  • Instant Manual Dispatch (911)│
│  • False Alarm Disarm Override  │
│  • Incident History & Snapshots │
└─────────────────────────────────┘
```

---

## 📁 Repository Structure

```
e:\AG epics\
├── vision/                      # TIER 1: Edge Vision Node
│   ├── config.py                # Camera, model, and DVR configurations
│   ├── detector.py              # YOLO11 Person & Fire detection + Demo fallback
│   ├── dvr.py                   # 300-frame circular buffer (incident.mp4 exporter)
│   ├── alert_client.py          # Asynchronous POST webhook dispatcher
│   ├── streamer.py              # Lightweight MJPEG streaming server (:8001)
│   ├── main.py                  # Vision Node CLI entry point
│   ├── incidents/               # Saved 10-second incident video clips
│   └── requirements.txt
│
├── backend/                     # TIER 2: Central API Gateway
│   ├── config.py                # Gateway ports, Twilio keys, and timeout settings
│   ├── models.py                # Pydantic schemas for alerts and telemetry
│   ├── main.py                  # FastAPI server (:8000)
│   ├── services/
│   │   ├── twilio_service.py    # Twilio SMS & Voice call dispatch (+ Demo mode)
│   │   ├── dms_manager.py       # 60-Second Dead Man's Switch state machine
│   │   └── stream_proxy.py      # Resilient MJPEG stream proxy
│   ├── static/alerts/           # Stored alert snapshot images
│   └── requirements.txt
│
├── mobile/                      # TIER 3: React Native / Expo App
│   ├── App.js                   # Main application with WebSocket & live controls
│   ├── app.json                 # Expo project manifest
│   ├── package.json             # NPM dependencies
│   ├── components/
│   │   ├── LiveStream.js        # Responsive MJPEG CCTV player
│   │   ├── DeadManSwitch.js     # 60s Countdown crisis card & override buttons
│   │   ├── IncidentHistory.js   # Audit trail of recorded dispatches
│   │   └── SettingsModal.js     # Gateway IP configuration modal
│   └── README.md
│
└── weights/                     # Pre-trained deep learning weights
    ├── yolo11n.pt               # YOLO11 nano model
    └── fire_smoke_yolo11.pt     # Fine-tuned D-Fire neural weights
```

---

## 🚀 Quickstart Guide

### Step 1: Start the API Backend (Tier 2)

Open Terminal 1:
```powershell
# Navigate to project root
cd "e:\AG epics"

# Run FastAPI Gateway
python -m backend.main
```
* **API Gateway**: `http://localhost:8000`
* **Live Video Relay**: `http://localhost:8000/stream`
* **Real-Time WebSocket**: `ws://localhost:8000/ws`
* **Swagger Documentation**: `http://localhost:8000/docs`

---

### Step 2: Start the AI Vision Node (Tier 1)

Open Terminal 2:
```powershell
cd "e:\AG epics"

# Option A: Run with your real Laptop Webcam / USB Camera (Index 0)
python -m vision.main --camera 0

# Option B: Run in Synthetic Simulation Mode (No camera or fire needed)
python -m vision.main --camera mock

# Option C: Run Headless (Background server mode without OpenCV window)
python -m vision.main --camera 0 --headless
```

#### Vision Node Features:
- **Instant Demo Mode**: Flick a lighter or strike a match in front of your camera. The built-in **color-heuristic demo fallback** detects the bright flame core immediately and labels it as `"Fire (Demo)"` without requiring custom weights!
- **10-Second Pre-Roll DVR**: As soon as fire is detected, the rolling 300-frame circular buffer automatically encodes and saves `vision/incidents/incident.mp4`.
- **Instant Alert Webhook**: The Vision Node transmits the snapshot image and occupant count to `http://localhost:8000/alerts`.

---

### Step 3: Start the Mobile Crisis Command App (Tier 3)

Open Terminal 3:
```powershell
cd "e:\AG epics\mobile"

# Install dependencies (first time only)
npm install

# Start the Expo development server
npx expo start
```

* **Physical Phone (iOS/Android)**: Scan the QR code using the **Expo Go** app. Click the ⚙️ Settings icon in the top right and enter your laptop's Wi-Fi IP (e.g. `http://192.168.1.100:8000`).
* **Web Browser Preview**: Press `w` in the terminal.

---

## ⏱️ How the 60-Second "Dead Man's Switch" Operates

```
[ Flame Detected by Vision Node ]
                 │
                 ▼
  [ POST /alerts to Backend ]
                 │
                 ▼
┌──────────────────────────────────────────────┐
│  60-SECOND DEAD MAN'S SWITCH COUNTDOWN       │
│  • Mobile App pulses red with 60s countdown  │
│  • Shows Occupants at risk & threat snapshot │
└───────┬──────────────────────────────┬───────┘
        │                              │
        │ OPTION A:                    │ OPTION B:
        │ User taps "False Alarm"      │ User taps "Dispatch 911 Now"
        │ (or calls /api/cancel)       │ OR 60 seconds expire
        ▼                              ▼
┌───────────────────────────┐  ┌───────────────────────────┐
│       DISARMED / SAFE     │  │   EMERGENCY DISPATCHED    │
│  • Countdown aborted      │  │  • Twilio Automated SMS   │
│  • System returns to Safe │  │  • Twilio Voice Call 911  │
│  • Event logged in audit  │  │  • First Responders alert │
└───────────────────────────┘  └───────────────────────────┘
```

---

## 📞 Twilio Emergency Dispatch Configuration

FireSight-AI supports both **Live Production Dispatch** and **Automated Simulation Mode**:

### Live Production Mode
Set your environment variables before starting `backend.main`:
```powershell
$env:TWILIO_ACCOUNT_SID="your_account_sid"
$env:TWILIO_AUTH_TOKEN="your_auth_token"
$env:TWILIO_FROM_NUMBER="+15551234567"
$env:EMERGENCY_DISPATCH_PHONE="+18005550199"
```

### Simulation / Demo Mode (Default)
If no Twilio credentials are provided, FireSight-AI activates its **Built-in Dispatch Simulator**:
- Logs simulated emergency SMS transmissions to Metro Emergency Services.
- Simulates automated text-to-speech voice call execution (`TwiML`).
- Allows you to demo the entire crisis management lifecycle with zero API costs.
