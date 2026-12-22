"""
Temporal Filter — sliding window to confirm detections before triggering alerts.
Prevents false alarms from single-frame noise, motion blur, or partial occlusions.
"""
import logging
import time
from collections import defaultdict
from typing import Dict, List, Optional, Tuple

from backend.services.detector import DetectionResult
from backend.config import TEMPORAL_WINDOW_SIZE, TEMPORAL_MIN_HITS

logger = logging.getLogger("v2x.temporal")


def _iou(box_a: Tuple[float, ...], box_b: Tuple[float, ...]) -> float:
    """Compute IoU between two (cx, cy, w, h) boxes (all normalised 0-1)."""
    ax1 = box_a[0] - box_a[2] / 2
    ay1 = box_a[1] - box_a[3] / 2
    ax2 = box_a[0] + box_a[2] / 2
    ay2 = box_a[1] + box_a[3] / 2

    bx1 = box_b[0] - box_b[2] / 2
    by1 = box_b[1] - box_b[3] / 2
    bx2 = box_b[0] + box_b[2] / 2
    by2 = box_b[1] + box_b[3] / 2

    ix1 = max(ax1, bx1)
    iy1 = max(ay1, by1)
    ix2 = min(ax2, bx2)
    iy2 = min(ay2, by2)

    inter = max(0, ix2 - ix1) * max(0, iy2 - iy1)
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


class TrackedObject:
    """Tracks a single object across frames."""

    def __init__(self, detection: DetectionResult, frame_idx: int):
        self.class_name = detection.class_name
        self.hit_frames: List[int] = [frame_idx]
        self.last_bbox = detection.bbox
        self.last_confidence = detection.confidence
        self.best_confidence = detection.confidence
        self.best_detection = detection
        self.last_seen = frame_idx
        self.alert_sent = False

    def update(self, detection: DetectionResult, frame_idx: int):
        self.hit_frames.append(frame_idx)
        self.last_bbox = detection.bbox
        self.last_confidence = detection.confidence
        self.last_seen = frame_idx
        if detection.confidence > self.best_confidence:
            self.best_confidence = detection.confidence
            self.best_detection = detection

    @property
    def hit_count(self) -> int:
        return len(self.hit_frames)

    @property
    def is_confirmed(self) -> bool:
        """Meets minimum hit threshold."""
        return self.hit_count >= TEMPORAL_MIN_HITS


class TemporalFilter:
    """
    Sliding-window temporal filter.

    Maintains tracked objects and only promotes detections to alerts
    when they appear in >= TEMPORAL_MIN_HITS out of TEMPORAL_WINDOW_SIZE frames.
    """

    def __init__(self):
        self._tracked: List[TrackedObject] = []
        self._frame_idx: int = 0
        self._iou_threshold: float = 0.3  # match threshold

    def update(self, detections: List[DetectionResult]) -> List[DetectionResult]:
        """
        Process new frame detections.

        Returns: list of CONFIRMED detections that should trigger alerts
                 (only returned once per tracked object)
        """
        self._frame_idx += 1
        confirmed: List[DetectionResult] = []

        # Match incoming detections to existing tracks
        matched_tracks = set()
        matched_dets = set()

        for d_idx, det in enumerate(detections):
            best_iou = 0.0
            best_t_idx = -1

            for t_idx, tracked in enumerate(self._tracked):
                if t_idx in matched_tracks:
                    continue
                if tracked.class_name != det.class_name:
                    continue

                iou_val = _iou(tracked.last_bbox, det.bbox)
                if iou_val > best_iou and iou_val > self._iou_threshold:
                    best_iou = iou_val
                    best_t_idx = t_idx

            if best_t_idx >= 0:
                # Update existing track
                self._tracked[best_t_idx].update(det, self._frame_idx)
                matched_tracks.add(best_t_idx)
                matched_dets.add(d_idx)
            else:
                # Start new track
                self._tracked.append(TrackedObject(det, self._frame_idx))

        # Check for confirmed tracks
        for tracked in self._tracked:
            if tracked.is_confirmed and not tracked.alert_sent:
                tracked.alert_sent = True
                confirmed.append(tracked.best_detection)

        # Prune old tracks (not seen in the window)
        self._tracked = [
            t for t in self._tracked
            if (self._frame_idx - t.last_seen) <= TEMPORAL_WINDOW_SIZE
        ]

        return confirmed

    def reset(self):
        """Clear all tracked objects."""
        self._tracked.clear()
        self._frame_idx = 0

    def get_active_tracks(self) -> List[dict]:
        """Get summary of currently active tracks."""
        return [
            {
                "class": t.class_name,
                "hits": t.hit_count,
                "confirmed": t.is_confirmed,
                "confidence": round(t.best_confidence, 3),
                "alert_sent": t.alert_sent,
            }
            for t in self._tracked
        ]


# Singleton
temporal_filter = TemporalFilter()
