"""
Zones Router — RSU zone management.
"""
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.database import get_db
from backend.models import Zone, Detection, Alert
from backend.schemas import ZoneCreate, ZoneUpdate

logger = logging.getLogger("v2x.router.zones")
router = APIRouter(prefix="/api/zones", tags=["Zones"])


@router.get("")
def get_zones(db: Session = Depends(get_db)):
    """List all RSU zones."""
    zones = db.query(Zone).order_by(Zone.name).all()
    return [z.to_dict() for z in zones]


@router.post("")
def create_zone(zone: ZoneCreate, db: Session = Depends(get_db)):
    """Create a new monitoring zone."""
    existing = db.query(Zone).filter(Zone.name == zone.name).first()
    if existing:
        raise HTTPException(status_code=400, detail="Zone name already exists")

    db_zone = Zone(**zone.model_dump())
    db.add(db_zone)
    db.commit()
    db.refresh(db_zone)
    return db_zone.to_dict()


@router.get("/{zone_id}")
def get_zone(zone_id: int, db: Session = Depends(get_db)):
    """Get a specific zone."""
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    return zone.to_dict()


@router.put("/{zone_id}")
def update_zone(zone_id: int, update: ZoneUpdate, db: Session = Depends(get_db)):
    """Update zone configuration."""
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")

    update_data = update.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(zone, key, value)

    db.commit()
    db.refresh(zone)
    return zone.to_dict()


@router.delete("/{zone_id}")
def delete_zone(zone_id: int, db: Session = Depends(get_db)):
    """Delete a zone."""
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")
    db.delete(zone)
    db.commit()
    return {"status": "deleted", "zone_id": zone_id}


@router.get("/{zone_id}/status")
def get_zone_status(zone_id: int, db: Session = Depends(get_db)):
    """Get zone health + last detection info."""
    zone = db.query(Zone).filter(Zone.id == zone_id).first()
    if not zone:
        raise HTTPException(status_code=404, detail="Zone not found")

    # Last detection for this zone
    last_det = (
        db.query(Detection)
        .filter(Detection.zone_id == zone_id)
        .order_by(desc(Detection.timestamp))
        .first()
    )

    # Total detections
    total_dets = db.query(Detection).filter(Detection.zone_id == zone_id).count()

    return {
        "zone": zone.to_dict(),
        "total_detections": total_dets,
        "last_detection": last_det.to_dict() if last_det else None,
        "is_active": zone.is_active,
    }
