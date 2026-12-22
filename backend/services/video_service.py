"""
Video Capture Service — handles webcam, video file, and RTSP streams.
"""
import asyncio
import logging
import time
import threading
from typing import Optional, Callable

import cv2
import numpy as np

logger = logging.getLogger("v2x.video")


class VideoService:
    """
    Async-friendly video capture from multiple sources.
    Uses a background thread for capture to avoid blocking the event loop.
    """

    def __init__(self):
        self._cap: Optional[cv2.VideoCapture] = None
        self._source: str = "0"
        self._is_running: bool = False
        self._frame: Optional[np.ndarray] = None
        self._frame_lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._fps: float = 0.0
        self._total_frames: int = 0
        self._frame_callback: Optional[Callable] = None

    @property
    def is_active(self) -> bool:
        return self._is_running and self._cap is not None and self._cap.isOpened()

    @property
    def source(self) -> str:
        return self._source

    @property
    def fps(self) -> float:
        return self._fps

    @property
    def total_frames(self) -> int:
        return self._total_frames

    def get_current_frame(self) -> Optional[np.ndarray]:
        """Get the most recent captured frame (thread-safe)."""
        with self._frame_lock:
            return self._frame.copy() if self._frame is not None else None

    def start(self, source: str = "0", target_fps: int = 25):
        """
        Start video capture.

        Args:
            source: "0" for webcam, file path for video, or rtsp:// URL
            target_fps: Target frames per second
        """
        self.stop()  # Stop any existing capture

        self._source = source

        # Parse source
        if source.isdigit():
            cap_source = int(source)
        else:
            cap_source = source

        logger.info(f"Opening video source: {source}")
        self._cap = cv2.VideoCapture(cap_source)

        if not self._cap.isOpened():
            logger.error(f"Failed to open video source: {source}")
            return False

        # Set properties
        if isinstance(cap_source, int):
            self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

        self._is_running = True
        self._total_frames = 0

        # Start capture thread
        self._thread = threading.Thread(
            target=self._capture_loop,
            args=(target_fps,),
            daemon=True,
            name="VideoCapture",
        )
        self._thread.start()
        logger.info(f"Video capture started: {source}")
        return True

    def stop(self):
        """Stop video capture."""
        self._is_running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=3)
        if self._cap:
            self._cap.release()
            self._cap = None
        self._frame = None
        logger.info("Video capture stopped.")

    def _capture_loop(self, target_fps: int):
        """Background thread: continuously captures frames."""
        frame_interval = 1.0 / target_fps
        fps_counter_start = time.perf_counter()
        fps_frame_count = 0

        while self._is_running:
            t0 = time.perf_counter()

            if not self._cap or not self._cap.isOpened():
                logger.warning("Video source lost. Attempting reconnect...")
                time.sleep(2)
                if self._source.isdigit():
                    self._cap = cv2.VideoCapture(int(self._source))
                else:
                    self._cap = cv2.VideoCapture(self._source)
                continue

            ret, frame = self._cap.read()

            if not ret:
                # For video files: loop back to start
                if not self._source.isdigit() and not self._source.startswith("rtsp"):
                    self._cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                else:
                    time.sleep(0.1)
                    continue

            with self._frame_lock:
                self._frame = frame

            self._total_frames += 1
            fps_frame_count += 1

            # Calculate FPS every second
            elapsed = time.perf_counter() - fps_counter_start
            if elapsed >= 1.0:
                self._fps = fps_frame_count / elapsed
                fps_frame_count = 0
                fps_counter_start = time.perf_counter()

            # Throttle to target FPS
            dt = time.perf_counter() - t0
            sleep_time = frame_interval - dt
            if sleep_time > 0:
                time.sleep(sleep_time)

    def get_frame_as_jpeg(self, quality: int = 80) -> Optional[bytes]:
        """Get current frame encoded as JPEG bytes."""
        frame = self.get_current_frame()
        if frame is None:
            return None
        _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, quality])
        return buffer.tobytes()

    def get_stats(self) -> dict:
        return {
            "source": self._source,
            "is_active": self.is_active,
            "fps": round(self._fps, 1),
            "total_frames": self._total_frames,
            "resolution": f"{int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}" if self._cap else "N/A",
        }


# Singleton
video_service = VideoService()
