"""
V2X Animal Detection System — FastAPI Application
Main entry point for the backend server.
"""
import asyncio
import base64
import logging
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from backend.config import (
    HOST, PORT, MODEL_PATH, YOLO_PRETRAINED, VIDEO_SOURCE,
    MODELS_DIR, CONFIDENCE_DAY, CONFIDENCE_NIGHT, NMS_IOU_THRESHOLD, SEED_ZONES,
)
from backend.database import init_db, SessionLocal
from backend.models import Zone
from backend.services.detector import detector
from backend.services.video_service import video_service
from backend.services.temporal_filter import temporal_filter
from backend.services.alert_service import alert_service
from backend.core.websocket_manager import ws_manager

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(name)s] %(levelname)s: %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("v2x.main")

# ── Detection loop control ─────────────────────
_detection_task: asyncio.Task = None
_detection_running = False


async def detection_loop():
    """
    Background task: captures frames → runs inference → filters → alerts.
    Runs continuously while the server is active and video is streaming.
    """
    global _detection_running
    _detection_running = True
    logger.info("Detection loop started.")

    frame_count = 0
    skip_frames = 2  # Process every Nth frame for performance

    while _detection_running:
        try:
            if not video_service.is_active or not detector.is_loaded:
                await asyncio.sleep(1)
                continue

            frame = video_service.get_current_frame()
            if frame is None:
                await asyncio.sleep(0.05)
                continue

            frame_count += 1
            if frame_count % skip_frames != 0:
                await asyncio.sleep(0.01)
                continue

            # Run inference in thread pool (CPU-bound)
            loop = asyncio.get_event_loop()
            detections = await loop.run_in_executor(
                None,
                detector.detect,
                frame,
                CONFIDENCE_DAY,
                NMS_IOU_THRESHOLD,
                False,  # night_mode auto-detected inside
            )

            if not detections:
                await asyncio.sleep(0.02)
                continue

            # Temporal filtering
            confirmed = temporal_filter.update(detections)

            if confirmed:
                db = SessionLocal()
                try:
                    for det in confirmed:
                        # Draw detections on frame for snapshot
                        annotated = detector.draw_detections(frame, [det])
                        await alert_service.process_detection(
                            detection=det,
                            frame=annotated,
                            db=db,
                            zone_id=1,  # Default zone
                        )
                finally:
                    db.close()

            await asyncio.sleep(0.02)

        except Exception as e:
            logger.error(f"Detection loop error: {e}", exc_info=True)
            await asyncio.sleep(1)

    logger.info("Detection loop stopped.")


def seed_zones():
    """Seed the database with predefined ghat corridor zones."""
    db = SessionLocal()
    try:
        existing = db.query(Zone).count()
        if existing > 0:
            return  # Already seeded

        for zone_data in SEED_ZONES:
            db.add(Zone(**zone_data))
        db.commit()
        logger.info(f"Seeded {len(SEED_ZONES)} monitoring zones.")
    finally:
        db.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    global _detection_task

    # ── STARTUP ──
    logger.info("=" * 60)
    logger.info("  V2X Animal Detection System — Starting Up")
    logger.info("=" * 60)

    # 1. Initialize database
    init_db()
    logger.info("Database initialized.")

    # 2. Seed zones
    seed_zones()

    # 3. Load YOLOv8 model
    model_path = MODEL_PATH
    # Determine if this is a custom-trained model or a pretrained COCO model
    pretrained_names = {"yolov8n.pt", "yolov8s.pt", "yolov8m.pt", "yolov8l.pt", "yolov8x.pt"}
    model_basename = Path(model_path).name
    is_custom = model_basename not in pretrained_names

    if not Path(model_path).exists():
        logger.warning(f"Model not found at {model_path}. Falling back to pretrained {YOLO_PRETRAINED}.")
        model_path = YOLO_PRETRAINED
        is_custom = False

    logger.info(f"Model path: {model_path}, custom_classes={is_custom}")

    try:
        if VIDEO_SOURCE:
            detector.load_model(model_path, custom_classes=is_custom)
    except Exception as e:
        logger.error(f"Model loading failed: {e}. System will run in demo mode.")

    # 4. Start video capture (if source configured)
    if VIDEO_SOURCE:
        success = video_service.start(VIDEO_SOURCE)
        if success:
            logger.info(f"Video capture started: {VIDEO_SOURCE}")
        else:
            logger.warning(f"Video source '{VIDEO_SOURCE}' not available.")

    # 5. Start detection loop
    _detection_task = asyncio.create_task(detection_loop())

    # 6. Start WebSocket heartbeat
    asyncio.create_task(ws_manager.heartbeat())

    logger.info("System ready. Dashboard: http://localhost:8000")
    logger.info("=" * 60)

    yield

    # ── SHUTDOWN ──
    global _detection_running
    _detection_running = False

    if _detection_task:
        _detection_task.cancel()

    video_service.stop()
    logger.info("System shutdown complete.")


# ── Create FastAPI App ─────────────────────────
app = FastAPI(
    title="V2X Animal Detection System",
    description="Real-Time Animal Detection on Forest Ghat Highways",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Mount Routers ──────────────────────────────
from backend.routers import alerts, detections, zones, analytics

app.include_router(alerts.router)
app.include_router(detections.router)
app.include_router(zones.router)
app.include_router(analytics.router)

# ── Serve Frontend Static Files ────────────────
frontend_dir = Path(__file__).resolve().parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


# ── Root — Serve Dashboard ─────────────────────
@app.get("/", response_class=HTMLResponse)
async def serve_dashboard():
    """Serve the main dashboard page."""
    index_path = frontend_dir / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>V2X Animal Detection — Frontend not found. Place files in /frontend/</h1>")


@app.get("/analytics", response_class=HTMLResponse)
async def serve_analytics():
    """Serve the analytics page."""
    page_path = frontend_dir / "analytics.html"
    if page_path.exists():
        return HTMLResponse(content=page_path.read_text(encoding="utf-8"))
    return HTMLResponse("<h1>Analytics page not found.</h1>")


# ── Video Feed Endpoint ────────────────────────
@app.get("/api/video/feed")
async def video_feed():
    """MJPEG stream of the live video feed with detection overlays."""

    async def generate():
        while True:
            frame = video_service.get_current_frame()
            if frame is not None and detector.is_loaded:
                # Run quick inference for overlay
                dets = detector.detect(frame, CONFIDENCE_DAY, NMS_IOU_THRESHOLD)
                if dets:
                    frame = detector.draw_detections(frame, dets)

                import cv2
                _, buffer = cv2.imencode('.jpg', frame, [cv2.IMWRITE_JPEG_QUALITY, 70])
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" +
                    buffer.tobytes() +
                    b"\r\n"
                )
            await asyncio.sleep(0.05)  # ~20 FPS

    return StreamingResponse(
        generate(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/api/video/snapshot")
async def video_snapshot():
    """Get a single JPEG snapshot of the current frame."""
    jpeg = video_service.get_frame_as_jpeg()
    if jpeg is None:
        return JSONResponse({"error": "No frame available"}, status_code=503)

    return StreamingResponse(
        iter([jpeg]),
        media_type="image/jpeg",
    )


# ── Video Source Control ───────────────────────
@app.post("/api/video/source")
async def set_video_source(source: str, fps: int = 25):
    """Change the video source at runtime."""
    from backend.config import DATA_DIR
    root = (DATA_DIR / "sample_videos").resolve()
    video = (root / Path(source).name).resolve()
    if video.parent != root or not video.is_file() or video.suffix.lower() not in {".mp4", ".avi", ".mov"}:
        return JSONResponse({"error": "Choose a local sample video"}, status_code=400)
    if not detector.is_loaded:
        return JSONResponse({"error": "Restart with --source and --model"}, status_code=409)
    success = video_service.start(str(video), target_fps=max(1, min(fps, 60)))
    temporal_filter.reset()
    return {
        "status": "started" if success else "failed",
        "source": source,
    }


@app.get("/api/video/sources")
async def list_video_sources():
    """List available video sources."""
    from backend.config import DATA_DIR
    sample_dir = DATA_DIR / "sample_videos"

    files = []
    if sample_dir.exists():
        files = [
            str(f.name) for f in sample_dir.iterdir()
            if f.suffix.lower() in ('.mp4', '.avi', '.mkv', '.mov', '.webm')
        ]

    return {
        "webcam": "0",
        "video_files": files,
        "sample_dir": str(sample_dir),
        "current_source": video_service.source,
        "is_active": video_service.is_active,
    }


# ── System Status ──────────────────────────────
@app.get("/api/system/status")
async def system_status():
    """Get overall system status."""
    db_path = Path(__file__).resolve().parent / "v2x_alerts.db"
    db_size_mb = db_path.stat().st_size / (1024 * 1024) if db_path.exists() else 0

    return {
        "model": detector.get_stats(),
        "video": video_service.get_stats() if video_service.is_active else {"is_active": False, "source": video_service.source},
        "websocket": ws_manager.stats,
        "temporal_filter": {
            "active_tracks": temporal_filter.get_active_tracks(),
        },
        "alerts_generated": alert_service.total_alerts,
        "db_size_mb": round(db_size_mb, 2),
    }
