# 🔥 FireSight-AI: Real-Time Mobile CCTV Surveillance & Emergency Dispatch Prototype

Enterprise-grade mobile crisis prototype for **FireSight-AI**. Connects to any IP/CCTV camera (or built-in webcam), runs live YOLO11 neural detection, streams real-time AI-annotated video to a React Native mobile app, and triggers instant emergency SOS dispatch to the fire station.

---

## 📁 Project Architecture

```
/firesight-mobile
  ├── backend/
  │   ├── requirements.txt   # FastAPI, Uvicorn, OpenCV, Ultralytics, WebSockets
  │   ├── vision.py          # VideoProcessor (YOLO11, Demo Lighter Heuristic, MJPEG)
  │   └── main.py            # FastAPI Gateway (CCTV Switch, Stream, Alerts WS, SOS Dispatch)
  ├── app/
  │   ├── package.json       # Expo & React Native dependencies
  │   ├── app.json           # Expo mobile manifest
  │   └── App.js             # Mobile UI (Live Video, WebSocket listener, SOS button)
  ├── run_backend.bat        # 1-Click launcher for Backend
  └── run_app.bat            # 1-Click launcher for Mobile App
```

---

## ⚡ Core Features

### 1. User Input: Dynamic CCTV Camera Switching
- Enter any **RTSP** or **HTTP** video stream URL (e.g. `rtsp://192.168.1.100:554/stream`).
- Enter **`0`** to stream directly from your laptop's built-in webcam.
- Tap **"Connect"** to hot-swap cameras instantly in real time without restarting the server.

### 2. Live CCTV Feed inside Mobile App
- Streams low-latency, hardware-accelerated **MJPEG video** directly into the mobile viewport.
- Displays AI bounding boxes, detection confidence percentages, occupant count, and streaming FPS.

### 3. AI Detection & Real-Time Alerting
- Runs **YOLO11** to track human presence (`person` class) in the room.
- Connects to `ws://<backend-ip>:8000/alerts` over WebSocket.
- When fire is detected:
  - App background dynamically transforms to **emergency alert red**.
  - Triggers **continuous vibration** on physical mobile devices.
  - Displays a high-profile pulsing warning banner: `🚨 CRITICAL FIRE DETECTED!`.

### 4. High-Profile Emergency Dispatch (SOS)
- Massive red **"DISPATCH FIRE STATION"** button at the bottom of the screen.
- Transmits an immediate SOS payload with the facility address (default: `"123 Main St, Apartment 4B"`).
- Backend logs the emergency transmission and dispatches first responders.
- Shows native confirmation dialog with Dispatch ID and timestamp.

### 5. Seamless Demo Fallback (CRITICAL FOR PRESENTATIONS)
- **Automatic Webcam Fallback**: If an IP camera URL is unreachable or drops during a demo, the backend seamlessly falls back to device `0` (built-in webcam).
- **Lighter Flame Heuristic**: If you don't have custom trained fire weights, the backend includes an instant color-based heuristic mask that detects **bright yellow/orange lighter and matchstick flames**. Flick a lighter in front of the camera, and it triggers the real-time alert and mobile alarm immediately!
- **Synthetic Mock Fallback**: If even the webcam is occupied or unavailable, it falls back to a simulated CCTV test feed so your presentation never breaks.

---

## 🚀 How to Run (Step-by-Step)

### Step 1: Start the Python FastAPI Backend

Open a terminal or double-click **`run_backend.bat`**:
```powershell
cd "e:\AG epics\firesight-mobile\backend"
python main.py
```

The terminal will print your local network IP:
```text
====================================================================
         FIRESIGHT-AI : MOBILE GATEWAY SERVER
====================================================================
  Local Host:         http://localhost:8000
  LAN Network IP:     http://192.168.29.80:8000
  Live Video Stream:  http://192.168.29.80:8000/stream
  Alerts WebSocket:   ws://192.168.29.80:8000/alerts
  Emergency Dispatch: POST http://192.168.29.80:8000/dispatch
====================================================================
```

---

### Step 2: Start the React Native Expo Mobile App

Open a second terminal or double-click **`run_app.bat`**:
```powershell
cd "e:\AG epics\firesight-mobile\app"
npm install
npx expo start
```

1. Install the free **Expo Go** app on your iPhone or Android phone.
2. Scan the **QR code** displayed in the terminal.
3. Make sure your phone is connected to the same Wi-Fi as your computer!
4. *(Optional)*: If your computer's Wi-Fi IP changes, tap the **⚙️ (Gear)** icon at the top right of the mobile app to set your IP address.

---

## 🧪 Testing the Live Demo

1. **Test Normal Video**: Look at your phone — you will see your live camera feed with a green `🛡️ ALL CLEAR` badge and live occupant counter.
2. **Test Lighter Flame Detection**: Strike a match or flick a cigarette lighter in front of the camera. The AI will immediately detect the flame, the phone will vibrate, the app will turn red, and a `🚨 CRITICAL FIRE DETECTED` alert will appear!
3. **Test Emergency SOS**: Tap the big red **"DISPATCH FIRE STATION"** button. The app will confirm the emergency dispatch and send first responders to the preset address.
