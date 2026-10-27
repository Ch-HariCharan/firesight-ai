# FireSight-AI : Mobile Crisis Command App (Tier 3)

React Native / Expo mobile application for **FireSight-AI**. Receives live video surveillance streams, real-time crisis telemetry via WebSockets, and controls the 60-second **Dead Man's Switch** escalation system.

---

## 📱 Features
1. **Live CCTV Stream Player**: Streams low-latency MJPEG video with AI bounding boxes from the Backend gateway (`/stream`).
2. **Dead Man's Switch Escalation Card**:
   - Glowing circular countdown timer (`60s... 59s...`).
   - Occupant count at risk & AI confidence.
   - Captured threat snapshot thumbnail.
3. **Emergency Override Controls**:
   - **Green Button ("False Alarm / Disarm")**: Cancels countdown and resets system to SAFE.
   - **Red Button ("Dispatch 911 Now")**: Immediately deploys emergency services via Twilio.
4. **Incident History**: Chronological audit trail of past threats, occupant counts, snapshots, and dispatch records.
5. **Gateway Settings Modal**: Change backend IP address to connect directly from a physical mobile device on local Wi-Fi (e.g. `http://192.168.1.X:8000`).

---

## 🚀 How to Run the Mobile App

### Prerequisites
Make sure you have [Node.js (v18+)](https://nodejs.org/) installed on your machine.

### 1. Install Dependencies
```bash
cd mobile
npm install
```

### 2. Start the Expo Development Server
```bash
npx expo start
```

### 3. Open on Your Device
- **Physical Device (iOS / Android)**:
  1. Install the free **Expo Go** app from the App Store / Google Play Store.
  2. Scan the QR code displayed in the terminal.
  3. In the app settings (⚙️ icon top right), set the Backend URL to your laptop's Wi-Fi IP (e.g. `http://192.168.1.100:8000`).
- **Web Preview**:
  - Press `w` in the terminal to view in your desktop web browser.
- **Android Emulator**:
  - Press `a` in the terminal (preset `http://10.0.2.2:8000` is pre-configured).
