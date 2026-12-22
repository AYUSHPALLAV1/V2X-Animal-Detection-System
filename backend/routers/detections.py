"""
Detections Router — detection history and frame access.
"""
import logging
from typing import Optional
from datetime import datetime, timezone, timedelta
from pathlib import Path

from fastapi import APIRouter, Depends, Query, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, extract

from backend.database import get_db
from backend.models import Detection
from backend.config import FRAMES_DIR

logger = logging.getLogger("v2x.router.detections")
router = APIRouter(prefix="/api/detections", tags=["Detections"])


@router.get("")
def get_detections(
    animal_class: Optional[str] = Query(None),
    hours: int = Query(24, ge=1, le=720),
    min_confidence: float = Query(0.0, ge=0, le=1),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Get detection history with filters."""
    query = db.query(Detection)

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = query.filter(Detection.timestamp >= cutoff)

    if animal_class:
        query = query.filter(Detection.animal_class == animal_class)
    if min_confidence > 0:
        query = query.filter(Detection.confidence >= min_confidence)

    total = query.count()
    detections = query.order_by(desc(Detection.timestamp)).offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "detections": [d.to_dict() for d in detections],
    }


@router.get("/recent")
def get_recent_detections(
    n: int = Query(10, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Get the last N detections."""
    detections = (
        db.query(Detection)
        .order_by(desc(Detection.timestamp))
        .limit(n)
        .all()
    )
    return [d.to_dict() for d in detections]


@router.get("/heatmap")
def get_detection_heatmap(
    days: int = Query(7, ge=1, le=30),
    db: Session = Depends(get_db),
):
    """
    Get hourly detection frequency for heatmap visualization.
    Returns a matrix: hour (0-23) × day-of-week (Mon-Sun).
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    detections = (
        db.query(Detection)
        .filter(Detection.timestamp >= cutoff)
        .all()
    )

    # Build heatmap data
    heatmap = {}  # {hour: {weekday: count}}
    for d in detections:
        if d.timestamp:
            h = d.timestamp.hour
            wd = d.timestamp.strftime("%A")
            if h not in heatmap:
                heatmap[h] = {}
            heatmap[h][wd] = heatmap[h].get(wd, 0) + 1

    # Format for frontend
    hours_data = []
    for hour in range(24):
        row = {"hour": hour}
        for day_name in ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]:
            row[day_name] = heatmap.get(hour, {}).get(day_name, 0)
        hours_data.append(row)

    return hours_data


@router.get("/{detection_id}")
def get_detection(detection_id: int, db: Session = Depends(get_db)):
    """Get a specific detection."""
    det = db.query(Detection).filter(Detection.id == detection_id).first()
    if not det:
        raise HTTPException(status_code=404, detail="Detection not found")
    return det.to_dict()


@router.get("/{detection_id}/frame")
def get_detection_frame(detection_id: int, db: Session = Depends(get_db)):
    """Get the captured frame image for a detection."""
    det = db.query(Detection).filter(Detection.id == detection_id).first()
    if not det:
        raise HTTPException(status_code=404, detail="Detection not found")

    if not det.frame_path:
        raise HTTPException(status_code=404, detail="No frame saved for this detection")

    frame_path = FRAMES_DIR / det.frame_path
    if not frame_path.exists():
        raise HTTPException(status_code=404, detail="Frame file not found on disk")

    return FileResponse(str(frame_path), media_type="image/jpeg")
