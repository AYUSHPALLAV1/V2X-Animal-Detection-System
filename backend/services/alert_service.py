"""
Alert Service — generates V2X BSM-style alerts from confirmed detections.
"""
import logging
import uuid
from datetime import datetime, timezone
from typing import Optional

import cv2
import numpy as np
from sqlalchemy.orm import Session

from backend.config import (
    RISK_LEVELS, RISK_META, FRAMES_DIR,
)
from backend.models import Detection, Alert
from backend.schemas import WebSocketAlert, BBox
from backend.services.detector import DetectionResult
from backend.services.distance_estimator import distance_estimator
from backend.core.websocket_manager import ws_manager
from backend.core.event_bus import event_bus, ALERT_CREATED

logger = logging.getLogger("v2x.alerts")


class AlertService:
    """Builds and broadcasts V2X alert packets from confirmed detections."""

    def __init__(self):
        self.total_alerts = 0

    async def process_detection(
        self,
        detection: DetectionResult,
        frame: Optional[np.ndarray],
        db: Session,
        zone_id: Optional[int] = None,
    ) -> Optional[dict]:
        """
        Full pipeline: detection → save → alert → broadcast.

        Returns the alert dict if one was created, None otherwise.
        """
        now = datetime.now(timezone.utc)

        # 1. Estimate distance
        distance = distance_estimator.estimate(
            detection.class_name,
            detection.bbox[3],  # bbox height normalized
        )

        # 2. Estimate lane
        lane = distance_estimator.estimate_lane(detection.bbox[0])

        # 3. Determine risk level
        risk_level = RISK_LEVELS.get(detection.class_name, "LOW")
        risk_meta = RISK_META.get(risk_level, RISK_META["LOW"])

        # 4. Save frame snapshot
        frame_filename = ""
        if frame is not None:
            try:
                frame_filename = f"det_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}.jpg"
                frame_path = FRAMES_DIR / frame_filename
                cv2.imwrite(str(frame_path), frame)
            except Exception as e:
                logger.warning(f"Failed to save frame: {e}")

        # 5. Save detection to DB
        db_detection = Detection(
            timestamp=now,
            animal_class=detection.class_name,
            confidence=detection.confidence,
            bbox_x=detection.bbox[0],
            bbox_y=detection.bbox[1],
            bbox_w=detection.bbox[2],
            bbox_h=detection.bbox[3],
            frame_path=frame_filename,
            zone_id=zone_id,
        )
        db.add(db_detection)
        db.flush()

        # 6. Build alert message
        distance_str = f"{distance:.0f}" if distance else "unknown"
        message = risk_meta["message_template"].format(
            animal=detection.class_name.replace("_", " ").title(),
            distance=distance_str,
        )

        # 7. Save alert to DB
        db_alert = Alert(
            detection_id=db_detection.id,
            risk_level=risk_level,
            message=message,
            distance_estimate=distance,
            lane_direction=lane,
            audio_type=risk_meta["audio"],
        )
        db.add(db_alert)
        db.commit()

        self.total_alerts += 1

        # 8. Build WebSocket message
        ws_message = {
            "type": "V2X_ANIMAL_ALERT",
            "alert_id": db_alert.id,
            "detection_id": db_detection.id,
            "timestamp": now.isoformat(),
            "animal": detection.class_name,
            "animal_display": detection.class_name.replace("_", " ").title(),
            "confidence": round(detection.confidence, 3),
            "risk_level": risk_level,
            "risk_color": risk_meta["color"],
            "distance_m": distance,
            "lane": lane,
            "message": message,
            "audio_alert": risk_meta["audio"],
            "priority": risk_meta["priority"],
            "bbox": {
                "x": round(detection.bbox[0], 4),
                "y": round(detection.bbox[1], 4),
                "w": round(detection.bbox[2], 4),
                "h": round(detection.bbox[3], 4),
            },
            "frame_path": frame_filename,
        }

        # 9. Broadcast via WebSocket
        await ws_manager.broadcast(ws_message)

        # 10. Publish event
        await event_bus.publish(ALERT_CREATED, ws_message)

        logger.info(
            f"ALERT [{risk_level}] {detection.class_name} "
            f"conf={detection.confidence:.2f} dist={distance_str}m lane={lane}"
        )

        return ws_message


# Singleton
alert_service = AlertService()
