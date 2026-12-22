"""
Pydantic schemas for API request/response validation.
"""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


# ── Zone ──────────────────────────────────────
class ZoneCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    description: str = ""
    camera_url: str = ""
    is_active: bool = True


class ZoneUpdate(BaseModel):
    name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    description: Optional[str] = None
    camera_url: Optional[str] = None
    is_active: Optional[bool] = None


class ZoneResponse(BaseModel):
    id: int
    name: str
    latitude: float
    longitude: float
    description: str
    camera_url: str
    is_active: bool
    created_at: Optional[datetime] = None

    class Config:
        from_attributes = True


# ── Detection ─────────────────────────────────
class BBox(BaseModel):
    x: float
    y: float
    w: float
    h: float


class DetectionResponse(BaseModel):
    id: int
    timestamp: Optional[datetime] = None
    animal_class: str
    confidence: float
    bbox: BBox
    frame_path: str
    zone_id: Optional[int] = None

    class Config:
        from_attributes = True


# ── Alert ─────────────────────────────────────
class AlertResponse(BaseModel):
    id: int
    detection_id: int
    risk_level: str
    message: str
    distance_estimate: Optional[float] = None
    lane_direction: str
    acknowledged: bool
    audio_type: str
    created_at: Optional[datetime] = None
    detection: Optional[DetectionResponse] = None

    class Config:
        from_attributes = True


# ── WebSocket Message ─────────────────────────
class WebSocketAlert(BaseModel):
    type: str = "V2X_ANIMAL_ALERT"
    alert_id: int
    timestamp: str
    animal: str
    confidence: float
    risk_level: str
    distance_m: Optional[float] = None
    lane: str = "approaching"
    message: str
    audio_alert: str
    bbox: BBox


# ── Analytics ─────────────────────────────────
class AnalyticsSummary(BaseModel):
    total_detections: int = 0
    total_alerts: int = 0
    active_zones: int = 0
    critical_alerts: int = 0
    high_alerts: int = 0
    medium_alerts: int = 0
    low_alerts: int = 0
    top_species: str = ""
    detections_today: int = 0


class SpeciesBreakdown(BaseModel):
    species: str
    count: int
    percentage: float


class TimelinePoint(BaseModel):
    hour: int
    count: int
    date: str


class RiskDistribution(BaseModel):
    risk_level: str
    count: int
    percentage: float


# ── Video Source ──────────────────────────────
class VideoSourceUpdate(BaseModel):
    source: str = Field(..., description="'0' for webcam, file path, or rtsp:// URL")
    zone_id: Optional[int] = None


# ── System Status ─────────────────────────────
class SystemStatus(BaseModel):
    model_loaded: bool = False
    model_name: str = ""
    video_source: str = ""
    video_active: bool = False
    fps: float = 0.0
    total_frames_processed: int = 0
    active_ws_connections: int = 0
    db_size_mb: float = 0.0
