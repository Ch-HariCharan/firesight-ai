"""
FireSight-AI Web Dashboard Server
Runs the Professional CCTV Surveillance & Threat Command Center web application.

Usage:
  python app.py
  Then open: http://localhost:5000
"""

import argparse
import time
from flask import Flask, Response, jsonify, render_template, request

from camera_stream import CameraStreamManager
from config import DEFAULT_CAMERA_INDEX

app = Flask(__name__)

# Global Camera Stream Manager
camera_manager: CameraStreamManager = None


@app.after_request
def add_cors_headers(response):
    """Allow cross-origin requests from Vercel cloud frontend."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization, X-Pinggy-No-Screen"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


def generate_frames():
    """Generator function that yields JPEG frames for MJPEG video streaming."""
    global camera_manager
    while True:
        frame_bytes = camera_manager.get_frame_jpeg()
        if frame_bytes is not None:
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
        time.sleep(0.02)  # ~50 FPS cap for web streaming


@app.route("/")
def index():
    """Renders the Professional CCTV Command Center Dashboard."""
    return render_template("dashboard.html")


@app.route("/mobile")
def mobile_view():
    """Renders the Dedicated Mobile Crisis Command App."""
    return render_template("mobile.html")


@app.route("/video_feed")
def video_feed():
    """MJPEG video stream endpoint for HTML <img> tag."""
    return Response(
        generate_frames(),
        mimetype="multipart/x-mixed-replace; boundary=frame",
    )


@app.route("/api/status")
def api_status():
    """Returns real-time telemetry metrics, people count, fire/smoke confidence, and logs."""
    global camera_manager
    metrics = camera_manager.get_metrics()
    return jsonify(metrics)


@app.route("/api/switch_camera", methods=["POST"])
def api_switch_camera():
    """
    Dynamically switches video feed between:
    - Laptop camera ('0')
    - External USB camera ('1', '2')
    - RTSP / HTTP IP CCTV stream ('rtsp://...', 'http://...') with optional ID & Password
    - Video files
    - Simulation mode ('mock')
    """
    global camera_manager
    data = request.get_json(force=True) or {}
    source = data.get("source", "0")
    username = data.get("username", "")
    password = data.get("password", "")
    protocol = data.get("protocol", "rtsp")
    port = data.get("port", "")
    stream_path = data.get("stream_path", "")
    success, message = camera_manager.switch_camera(
        new_source=source,
        username=username,
        password=password,
        protocol=protocol,
        port=port,
        stream_path=stream_path,
    )
    return jsonify({"success": success, "message": message})


@app.route("/api/phone_frame", methods=["POST"])
def api_phone_frame():
    """Receives live JPEG frames uploaded from a mobile phone's camera."""
    global camera_manager
    frame_bytes = None
    if "frame" in request.files:
        frame_bytes = request.files["frame"].read()
    elif request.data:
        frame_bytes = request.data

    if not frame_bytes:
        return jsonify({"success": False, "message": "Empty frame payload"}), 400

    rotation = request.args.get("rot", 0, type=int)
    ok = camera_manager.push_phone_frame(frame_bytes, rotation=rotation)
    return jsonify({"success": ok})


@app.route("/api/snapshot", methods=["POST"])
def api_snapshot():
    """Captures and saves a snapshot into the alerts/ directory."""
    global camera_manager
    filename = camera_manager.capture_snapshot(prefix="web_cctv_alert")
    if filename:
        return jsonify({"success": True, "filename": filename})
    return jsonify({"success": False, "message": "Failed to capture frame."}), 500


@app.route("/api/toggle_sound", methods=["POST"])
def api_toggle_sound():
    """Toggles siren sound alerts on or off."""
    global camera_manager
    is_enabled = camera_manager.toggle_sound()
    return jsonify({"success": True, "enabled": is_enabled})


@app.route("/api/toggle_smoke", methods=["POST"])
def api_toggle_smoke():
    """Toggles smoke detection on or off."""
    global camera_manager
    is_enabled = camera_manager.toggle_smoke()
    return jsonify({"success": True, "enabled": is_enabled})


@app.route("/api/sensitivity", methods=["POST"])
def api_sensitivity():
    """Dynamically updates the fire detection sensitivity threshold."""
    global camera_manager
    data = request.get_json(force=True) or {}
    threshold = float(data.get("threshold", 0.40))
    new_thresh = camera_manager.set_sensitivity(threshold)
    return jsonify({"success": True, "threshold": new_thresh})


def main():
    parser = argparse.ArgumentParser(description="FireSight-AI Web Dashboard Server")
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host address to bind to (default: 0.0.0.0 for all interfaces)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Port number to bind to (default: 5000)",
    )
    parser.add_argument(
        "--camera",
        type=str,
        default=str(DEFAULT_CAMERA_INDEX),
        help=f"Initial camera device index or RTSP stream (default: {DEFAULT_CAMERA_INDEX})",
    )
    args = parser.parse_args()

    global camera_manager
    print("=" * 65)
    print("    FIRESIGHT-AI : WEB SURVEILLANCE COMMAND CENTER")
    print("=" * 65)
    print(f"[FireSight] Initializing Camera Stream on source [{args.camera}]...")
    camera_manager = CameraStreamManager()
    if str(args.camera) != "0":
        camera_manager.switch_camera(args.camera)

    import socket
    local_ip = "127.0.0.1"
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
    except Exception:
        pass

    print(f"\n[FireSight] System Live & Ready!")
    print(f"  👉 On this Computer:    http://localhost:{args.port}")
    print(f"  👉 On your Mobile Phone: http://{local_ip}:{args.port}/mobile\n")
    print("  (Make sure your mobile phone is connected to the same Wi-Fi!)")
    print("=" * 65 + "\n")

    # Run Flask server (threaded for multi-client video streaming)
    app.run(host=args.host, port=args.port, threaded=True, debug=False)


if __name__ == "__main__":
    main()
