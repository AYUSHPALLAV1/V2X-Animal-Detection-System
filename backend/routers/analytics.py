"""
Analytics Router — dashboard analytics and reporting endpoints.
"""
import logging
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.database import get_db
from backend.models import Detection, Alert, Zone

logger = logging.getLogger("v2x.router.analytics")
router = APIRouter(prefix="/api/analytics", tags=["Analytics"])


@router.get("/summary")
def get_summary(db: Session = Depends(get_db)):
    """Overall system summary for the dashboard."""
    now = datetime.now(timezone.utc)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)

    total_detections = db.query(Detection).count()
    total_alerts = db.query(Alert).count()
    detections_today = db.query(Detection).filter(Detection.timestamp >= today_start).count()
    active_zones = db.query(Zone).filter(Zone.is_active == True).count()

    # Risk breakdown (all time)
    critical = db.query(Alert).filter(Alert.risk_level == "CRITICAL").count()
    high = db.query(Alert).filter(Alert.risk_level == "HIGH").count()
    medium = db.query(Alert).filter(Alert.risk_level == "MEDIUM").count()
    low = db.query(Alert).filter(Alert.risk_level == "LOW").count()

    # Top species
    top = (
        db.query(Detection.animal_class, func.count(Detection.id).label("cnt"))
        .group_by(Detection.animal_class)
        .order_by(desc("cnt"))
        .first()
    )

    return {
        "total_detections": total_detections,
        "total_alerts": total_alerts,
        "detections_today": detections_today,
        "active_zones": active_zones,
        "critical_alerts": critical,
        "high_alerts": high,
        "medium_alerts": medium,
        "low_alerts": low,
        "top_species": top[0] if top else "N/A",
        "top_species_count": top[1] if top else 0,
    }


@router.get("/species")
def get_species_breakdown(
    hours: int = Query(720, ge=1, le=8760),
    db: Session = Depends(get_db),
):
    """Species-wise detection breakdown."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    rows = (
        db.query(Detection.animal_class, func.count(Detection.id).label("cnt"))
        .filter(Detection.timestamp >= cutoff)
        .group_by(Detection.animal_class)
        .order_by(desc("cnt"))
        .all()
    )

    total = sum(r[1] for r in rows)
    return [
        {
            "species": r[0],
            "count": r[1],
            "percentage": round((r[1] / total) * 100, 1) if total > 0 else 0,
        }
        for r in rows
    ]


@router.get("/timeline")
def get_timeline(
    days: int = Query(7, ge=1, le=90),
    granularity: str = Query("hourly", description="'hourly' or 'daily'"),
    db: Session = Depends(get_db),
):
    """Time-series detection data."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    detections = (
        db.query(Detection)
        .filter(Detection.timestamp >= cutoff)
        .order_by(Detection.timestamp)
        .all()
    )

    if granularity == "daily":
        buckets = {}
        for d in detections:
            key = d.timestamp.strftime("%Y-%m-%d") if d.timestamp else "unknown"
            buckets[key] = buckets.get(key, 0) + 1
        return [{"date": k, "count": v} for k, v in sorted(buckets.items())]
    else:
        buckets = {}
        for d in detections:
            if d.timestamp:
                key = d.timestamp.strftime("%Y-%m-%d %H:00")
            else:
                key = "unknown"
            buckets[key] = buckets.get(key, 0) + 1
        return [{"datetime": k, "count": v} for k, v in sorted(buckets.items())]


@router.get("/risk")
def get_risk_distribution(
    hours: int = Query(720, ge=1, le=8760),
    db: Session = Depends(get_db),
):
    """Risk level distribution."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    rows = (
        db.query(Alert.risk_level, func.count(Alert.id).label("cnt"))
        .filter(Alert.created_at >= cutoff)
        .group_by(Alert.risk_level)
        .all()
    )

    total = sum(r[1] for r in rows)
    result = []
    for level in ["CRITICAL", "HIGH", "MEDIUM", "LOW"]:
        count = next((r[1] for r in rows if r[0] == level), 0)
        result.append({
            "risk_level": level,
            "count": count,
            "percentage": round((count / total) * 100, 1) if total > 0 else 0,
        })

    return result


@router.get("/peak-hours")
def get_peak_hours(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
):
    """Identify peak detection hours (advanced analytics)."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)

    detections = (
        db.query(Detection)
        .filter(Detection.timestamp >= cutoff)
        .all()
    )

    hour_counts = [0] * 24
    for d in detections:
        if d.timestamp:
            hour_counts[d.timestamp.hour] += 1

    return {
        "hours": [{"hour": h, "count": c} for h, c in enumerate(hour_counts)],
        "peak_hour": hour_counts.index(max(hour_counts)) if any(hour_counts) else 0,
        "peak_count": max(hour_counts) if any(hour_counts) else 0,
        "dawn_dusk_total": sum(hour_counts[5:8]) + sum(hour_counts[17:20]),
        "night_total": sum(hour_counts[20:24]) + sum(hour_counts[0:5]),
        "day_total": sum(hour_counts[8:17]),
    }


@router.get("/zone-comparison")
def get_zone_comparison(db: Session = Depends(get_db)):
    """Compare detection counts across zones (advanced)."""
    zones = db.query(Zone).all()
    result = []

    for zone in zones:
        det_count = db.query(Detection).filter(Detection.zone_id == zone.id).count()
        critical = (
            db.query(Alert)
            .join(Detection)
            .filter(Detection.zone_id == zone.id, Alert.risk_level == "CRITICAL")
            .count()
        )
        result.append({
            "zone_id": zone.id,
            "zone_name": zone.name,
            "total_detections": det_count,
            "critical_alerts": critical,
            "latitude": zone.latitude,
            "longitude": zone.longitude,
        })

    return sorted(result, key=lambda x: x["total_detections"], reverse=True)
