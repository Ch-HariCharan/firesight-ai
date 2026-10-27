"""
FireSight-AI: Video Stream Proxy
Proxies the live MJPEG video stream from the Vision Node to mobile and web clients.
Includes a standby test pattern generator when the Vision Node is starting or disconnected.
"""

import time
from typing import AsyncGenerator
import aiohttp
import cv2
import numpy as np

from ..config import VISION_NODE_STREAM_URL


def generate_placeholder_frame(message: str = "AWAITING VISION NODE...") -> bytes:
    """Generates a 640x360 placeholder JPEG with high-tech CCTV standby graphics."""
    img = np.zeros((360, 640, 3), dtype=np.uint8)
    # Dark slate background with grid lines
    img[:] = (20, 24, 30)
    for y in range(0, 360, 40):
        cv2.line(img, (0, y), (640, y), (30, 36, 45), 1)
    for x in range(0, 640, 40):
        cv2.line(img, (x, 0), (x, 360), (30, 36, 45), 1)

    # Glowing border
    cv2.rectangle(img, (2, 2), (637, 357), (60, 70, 90), 2)

    # Title & status text
    cv2.putText(
        img,
        "FIRESIGHT-AI | CENTRAL GATEWAY",
        (160, 160),
        cv2.FONT_HERSHEY_DUPLEX,
        0.65,
        (255, 190, 0),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        img,
        f"[!] {message}",
        (170, 200),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        (140, 160, 180),
        1,
        cv2.LINE_AA,
    )
    cv2.putText(
        img,
        f"Target: {VISION_NODE_STREAM_URL}",
        (185, 230),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.40,
        (100, 115, 130),
        1,
        cv2.LINE_AA,
    )

    ret, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
    return buf.tobytes() if ret else b""


async def proxy_mjpeg_stream() -> AsyncGenerator[bytes, None]:
    """
    Asynchronously streams MJPEG chunks from Vision Node to the client.
    Gracefully falls back to animated standby frames if Vision Node is offline.
    """
    while True:
        try:
            timeout = aiohttp.ClientTimeout(total=None, connect=3.0, sock_read=None)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(VISION_NODE_STREAM_URL) as response:
                    if response.status == 200:
                        async for chunk in response.content.iter_chunked(4096):
                            yield chunk
                    else:
                        placeholder = generate_placeholder_frame(f"HTTP {response.status} FROM VISION NODE")
                        yield (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n\r\n" + placeholder + b"\r\n"
                        )
                        time.sleep(1.0)
        except Exception:
            # Vision node is offline or connecting
            placeholder = generate_placeholder_frame("CONNECTING TO VISION NODE (PORT 8001)...")
            yield (
                b"--frame\r\n"
                b"Content-Type: image/jpeg\r\n\r\n" + placeholder + b"\r\n"
            )
            time.sleep(1.0)
