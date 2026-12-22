"""
SQLAlchemy ORM Models for V2X Animal Detection.
"""
import json
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text, ForeignKey
)
from sqlalchemy.orm import relationship

from backend.database import Base


def _utcnow():
    return datetime.now(timezone.utc)


class Zone(Base):
    """An RSU (Road-Side Unit) monitoring zone on a ghat corridor."""
    __tablename__ = "zones"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False, unique=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    description = Column(Text, default="")
    camera_url = Column(String(500), default="")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=_utcnow)

    detections = relationship("Detection", back_populates="zone", cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "description": self.description,
            "camera_url": self.camera_url,
            "is_active": self.is_active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Detection(Base):
    """A single animal detection event from the YOLOv8 model."""
    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(DateTime, default=_utcnow, index=True)
    animal_class = Column(String(50), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    bbox_x = Column(Float, nullable=False)  # normalized 0-1
    bbox_y = Column(Float, nullable=False)
    bbox_w = Column(Float, nullable=False)
    bbox_h = Column(Float, nullable=False)
    frame_path = Column(String(500), default="")
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=True)

    zone = relationship("Zone", back_populates="detections")
    alert = relationship("Alert", back_populates="detection", uselist=False, cascade="all, delete-orphan")

    def to_dict(self):
        return {
            "id": self.id,
            "timestamp": self.timestamp.isoformat() if self.timestamp else None,
            "animal_class": self.animal_class,
            "confidence": round(self.confidence, 3),
            "bbox": {
                "x": round(self.bbox_x, 4),
                "y": round(self.bbox_y, 4),
                "w": round(self.bbox_w, 4),
                "h": round(self.bbox_h, 4),
            },
            "frame_path": self.frame_path,
            "zone_id": self.zone_id,
        }


class Alert(Base):
    """A driver alert generated from a confirmed detection."""
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    detection_id = Column(Integer, ForeignKey("detections.id"), nullable=False)
    risk_level = Column(String(20), nullable=False, index=True)  # CRITICAL, HIGH, MEDIUM, LOW
    message = Column(Text, nullable=False)
    distance_estimate = Column(Float, nullable=True)  # meters
    lane_direction = Column(String(50), default="approaching")
    acknowledged = Column(Boolean, default=False)
    audio_type = Column(String(20), default="medium")  # critical, high, medium, low
    created_at = Column(DateTime, default=_utcnow, index=True)

    detection = relationship("Detection", back_populates="alert")

    def to_dict(self):
        return {
            "id": self.id,
            "detection_id": self.detection_id,
            "risk_level": self.risk_level,
            "message": self.message,
            "distance_estimate": round(self.distance_estimate, 1) if self.distance_estimate else None,
            "lane_direction": self.lane_direction,
            "acknowledged": self.acknowledged,
            "audio_type": self.audio_type,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "detection": self.detection.to_dict() if self.detection else None,
        }


class AnalyticsSnapshot(Base):
    """Hourly analytics aggregation for a zone."""
    __tablename__ = "analytics_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    zone_id = Column(Integer, ForeignKey("zones.id"), nullable=True)
    date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD
    hour = Column(Integer, nullable=False)  # 0-23
    total_detections = Column(Integer, default=0)
    animal_breakdown = Column(Text, default="{}")  # JSON string
    peak_species = Column(String(50), default="")
    avg_confidence = Column(Float, default=0.0)
    critical_alerts = Column(Integer, default=0)
    high_alerts = Column(Integer, default=0)
    medium_alerts = Column(Integer, default=0)
    low_alerts = Column(Integer, default=0)

    def to_dict(self):
        return {
            "id": self.id,
            "zone_id": self.zone_id,
            "date": self.date,
            "hour": self.hour,
            "total_detections": self.total_detections,
            "animal_breakdown": json.loads(self.animal_breakdown) if self.animal_breakdown else {},
            "peak_species": self.peak_species,
            "avg_confidence": round(self.avg_confidence, 3),
            "critical_alerts": self.critical_alerts,
            "high_alerts": self.high_alerts,
            "medium_alerts": self.medium_alerts,
            "low_alerts": self.low_alerts,
        }
