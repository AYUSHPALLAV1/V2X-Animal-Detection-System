"""
Distance Estimator — estimates animal distance from camera using bounding box geometry.
"""
import logging
from typing import Optional, Tuple

from backend.config import ANIMAL_HEIGHTS, FOCAL_LENGTH_PX

logger = logging.getLogger("v2x.distance")


class DistanceEstimator:
    """
    Estimates distance to detected animal using pinhole camera model.

    Formula: distance = (real_height × focal_length) / bbox_height_px

    Where:
    - real_height: known average height of the animal species (meters)
    - focal_length: camera focal length in pixels (calibratable)
    - bbox_height_px: height of the bounding box in pixels
    """

    def __init__(self, focal_length_px: float = FOCAL_LENGTH_PX, frame_height: int = 640):
        self.focal_length_px = focal_length_px
        self.frame_height = frame_height

    def estimate(
        self,
        class_name: str,
        bbox_h_normalized: float,
        frame_height: Optional[int] = None,
    ) -> Optional[float]:
        """
        Estimate distance in meters.

        Args:
            class_name: Animal class name (must be in ANIMAL_HEIGHTS)
            bbox_h_normalized: Bounding box height (0-1 normalized)
            frame_height: Actual frame height in pixels (overrides default)

        Returns:
            Estimated distance in meters, or None if cannot estimate
        """
        real_height = ANIMAL_HEIGHTS.get(class_name)
        if real_height is None:
            logger.warning(f"No height prior for class: {class_name}")
            return None

        fh = frame_height or self.frame_height
        bbox_height_px = bbox_h_normalized * fh

        if bbox_height_px < 5:
            # Too small to estimate reliably
            return None

        distance = (real_height * self.focal_length_px) / bbox_height_px

        # Clamp to reasonable range
        distance = max(5.0, min(distance, 500.0))

        return round(distance, 1)

    def estimate_lane(
        self,
        bbox_cx_normalized: float,
    ) -> str:
        """
        Estimate which lane/direction the animal is relative to the vehicle.

        Args:
            bbox_cx_normalized: Bounding box center X (0-1, 0=left, 1=right)

        Returns:
            Lane direction string
        """
        if bbox_cx_normalized < 0.33:
            return "left_lane"
        elif bbox_cx_normalized > 0.66:
            return "right_lane"
        else:
            return "center_ahead"


# Singleton
distance_estimator = DistanceEstimator()
