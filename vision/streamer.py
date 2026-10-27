"""
FireSight-AI: Vision Streaming Server
Exposes live MJPEG video stream with bounding boxes and HUD overlays for local monitoring
and for consumption by the Cloud Backend / Mobile App.
"""

from http.server import BaseHTTPRequestHandler, HTTPServer
import socketserver
import threading
import time
from typing import Generator, Optional
import cv2
import numpy as np


class StreamBroadcaster:
    """
    Thread-safe frame buffer holding the latest annotated frame and encoded JPEG.
    """

    def __init__(self):
        self.lock = threading.Lock()
        self.latest_frame: Optional[np.ndarray] = None
        self.latest_jpeg: Optional[bytes] = None

    def update(self, frame: np.ndarray) -> None:
        """Updates the latest frame and pre-encodes JPEG for clients."""
        ret, buf = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
        if ret:
            with self.lock:
                self.latest_frame = frame
                self.latest_jpeg = buf.tobytes()

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self.lock:
            return self.latest_jpeg


# Global broadcaster instance for the vision node
broadcaster = StreamBroadcaster()


def generate_mjpeg_frames() -> Generator[bytes, None, None]:
    """
    Generator function that yields JPEG multipart bytes for MJPEG streaming.
    Usable in FastAPI, Flask, or standard HTTP streaming.
    """
    while True:
        frame_bytes = broadcaster.get_latest_jpeg()
        if frame_bytes is not None:
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
            )
        time.sleep(0.033)  # ~30 FPS


class StreamingHandler(BaseHTTPRequestHandler):
    """Simple, high-performance MJPEG streaming handler over BaseHTTPRequestHandler."""

    def do_GET(self):
        if self.path in ("/stream", "/video_feed", "/"):
            self.send_response(200)
            self.send_header("Age", "0")
            self.send_header("Cache-Control", "no-cache, private")
            self.send_header("Pragma", "no-cache")
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.end_headers()

            try:
                for frame in generate_mjpeg_frames():
                    self.wfile.write(frame)
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif self.path == "/snapshot":
            jpeg = broadcaster.get_latest_jpeg()
            if jpeg:
                self.send_response(200)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpeg)))
                self.end_headers()
                self.wfile.write(jpeg)
            else:
                self.send_response(503)
                self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        # Suppress noisy HTTP request logging in terminal
        return


class ThreadedHTTPServer(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def start_streaming_server(host: str = "0.0.0.0", port: int = 8001) -> threading.Thread:
    """Launches the Vision Node's lightweight MJPEG server on a background daemon thread."""
    server = ThreadedHTTPServer((host, port), StreamingHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    print(f"[VisionStreamer] MJPEG Stream live at http://{host}:{port}/stream")
    return server_thread
