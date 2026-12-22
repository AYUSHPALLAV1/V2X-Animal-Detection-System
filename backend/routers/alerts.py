"""
Alerts Router — CRUD + WebSocket endpoint for real-time alerts.
"""
import logging
from typing import Optional
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.database import get_db
from backend.models import Alert, Detection
from backend.core.websocket_manager import ws_manager

logger = logging.getLogger("v2x.router.alerts")
router = APIRouter(prefix="/api/alerts", tags=["Alerts"])


@router.get("")
def get_alerts(
    risk_level: Optional[str] = Query(None, description="Filter by risk level: CRITICAL, HIGH, MEDIUM, LOW"),
    acknowledged: Optional[bool] = Query(None),
    hours: int = Query(24, ge=1, le=720, description="Look back N hours"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """Get recent alerts with optional filters."""
    query = db.query(Alert).join(Detection)

    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = query.filter(Alert.created_at >= cutoff)

    if risk_level:
        query = query.filter(Alert.risk_level == risk_level.upper())
    if acknowledged is not None:
        query = query.filter(Alert.acknowledged == acknowledged)

    total = query.count()
    alerts = query.order_by(desc(Alert.created_at)).offset(offset).limit(limit).all()

    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "alerts": [a.to_dict() for a in alerts],
    }


@router.get("/stats")
def get_alert_stats(
    db: Session = Depends(get_db),
):
    """Get alert summary statistics."""
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    week_start = today_start - timedelta(days=7)

    # Today stats
    today_q = db.query(Alert).filter(Alert.created_at >= today_start)
    today_total = today_q.count()
    today_critical = today_q.filter(Alert.risk_level == "CRITICAL").count()
    today_high = today_q.filter(Alert.risk_level == "HIGH").count()
    today_medium = today_q.filter(Alert.risk_level == "MEDIUM").count()
    today_low = today_q.filter(Alert.risk_level == "LOW").count()

    # Week stats
    week_total = db.query(Alert).filter(Alert.created_at >= week_start).count()

    # All time
    all_total = db.query(Alert).count()

    # Most common species today
    top_species_row = (
        db.query(Detection.animal_class, func.count(Detection.id).label("cnt"))
        .join(Alert)
        .filter(Alert.created_at >= today_start)
        .group_by(Detection.animal_class)
        .order_by(desc("cnt"))
        .first()
    )
    top_species = top_species_row[0] if top_species_row else "N/A"

    # Unacknowledged count
    unacknowledged = db.query(Alert).filter(Alert.acknowledged == False).count()

    return {
        "today": {
            "total": today_total,
            "critical": today_critical,
            "high": today_high,
            "medium": today_medium,
            "low": today_low,
        },
        "week_total": week_total,
        "all_time_total": all_total,
        "top_species_today": top_species,
        "unacknowledged": unacknowledged,
    }


@router.get("/{alert_id}")
def get_alert(alert_id: int, db: Session = Depends(get_db)):
    """Get a specific alert with full detection details."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    return alert.to_dict()


@router.post("/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int, db: Session = Depends(get_db)):
    """Mark an alert as acknowledged by the driver."""
    alert = db.query(Alert).filter(Alert.id == alert_id).first()
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    alert.acknowledged = True
    db.commit()
    return {"status": "acknowledged", "alert_id": alert_id}


# ── WebSocket Endpoint ────────────────────────
@router.websocket("/ws")
async def websocket_alerts(websocket: WebSocket):
    """
    Real-time WebSocket for alert streaming.
    Connect: ws://localhost:8000/api/alerts/ws
    """
    await ws_manager.connect(websocket)
    try:
        # Send welcome message
        await ws_manager.send_personal(websocket, {
            "type": "CONNECTED",
            "message": "V2X Alert stream connected.",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "active_connections": ws_manager.active_count,
        })

        # Keep connection alive
        while True:
            data = await websocket.receive_text()
            # Client can send acknowledgements or control messages
            if data == "ping":
                await ws_manager.send_personal(websocket, {"type": "pong"})

    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        await ws_manager.disconnect(websocket)
