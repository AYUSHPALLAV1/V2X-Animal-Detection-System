"""
YOLOv8 Inference Engine — loads model and runs detection on frames.
"""
import logging
import time
from typing import List, Dict, Optional, Tuple

import cv2
import numpy as np

logger = logging.getLogger("v2x.detector")


class DetectionResult:
    """A single detection from YOLOv8."""

    def __init__(
        self,
        class_name: str,
        confidence: float,
        bbox: Tuple[float, float, float, float],  # x_center, y_center, w, h (normalized 0-1)
        class_id: int = -1,
    ):
        self.class_name = class_name
        self.confidence = confidence
        self.bbox = bbox  # (cx, cy, w, h) normalized
        self.class_id = class_id

    def to_dict(self) -> dict:
        return {
            "class_name": self.class_name,
            "confidence": round(self.confidence, 4),
            "bbox": {
                "x": round(self.bbox[0], 4),
                "y": round(self.bbox[1], 4),
                "w": round(self.bbox[2], 4),
                "h": round(self.bbox[3], 4),
            },
        }


class AnimalDetector:
    """
    YOLOv8-based animal detector.

    Supports:
    - Fine-tuned model (best.pt with 9 custom classes)
    - Pretrained COCO model (maps COCO animal classes to our classes)
    - CLAHE night enhancement
    """

    def __init__(self):
        self.model = None
        self.model_name = ""
        self.is_custom_model = False
        self.device = "cpu"
        self.class_names: List[str] = []
        self.total_inferences = 0
        self.avg_inference_ms = 0.0
        self._inference_times: List[float] = []

    def load_model(self, model_path: str, custom_classes: bool = False):
        """Load a YOLOv8 model from .pt weights file."""
        try:
            from ultralytics import YOLO

            logger.info(f"Loading model: {model_path}")
            self.model = YOLO(model_path)
            self.model_name = model_path.split("/")[-1].split("\\")[-1]
            self.is_custom_model = custom_classes

            # Detect device
            try:
                import torch
                if torch.cuda.is_available():
                    self.device = "cuda"
                    logger.info("Using GPU (CUDA) for inference.")
                else:
                    self.device = "cpu"
                    logger.info("Using CPU for inference.")
            except ImportError:
                self.device = "cpu"
                logger.info("PyTorch CUDA not available, using CPU.")

            # Get class names from model
            self.class_names = list(self.model.names.values())
            logger.info(f"Model loaded: {self.model_name}, classes: {self.class_names}")
            return True

        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            return False

    @property
    def is_loaded(self) -> bool:
        return self.model is not None

    def _apply_clahe(self, frame: np.ndarray) -> np.ndarray:
        """Apply CLAHE for low-light/nighttime enhancement."""
        lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
        l_channel, a, b = cv2.split(lab)

        # Check average brightness
        avg_brightness = np.mean(l_channel)
        if avg_brightness > 100:
            # Day mode — no enhancement needed
            return frame

        clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))
        l_channel = clahe.apply(l_channel)
        enhanced = cv2.merge([l_channel, a, b])
        return cv2.cvtColor(enhanced, cv2.COLOR_LAB2BGR)

    def detect(
        self,
        frame: np.ndarray,
        confidence_threshold: float = 0.50,
        iou_threshold: float = 0.45,
        night_mode: bool = False,
    ) -> List[DetectionResult]:
        """
        Run YOLOv8 inference on a frame.

        Args:
            frame: BGR image (OpenCV format)
            confidence_threshold: Min confidence to keep
            iou_threshold: NMS IoU threshold
            night_mode: Apply CLAHE enhancement

        Returns:
            List of DetectionResult objects
        """
        if not self.is_loaded:
            return []

        from backend.config import COCO_DEMO_MAPPING

        # Night enhancement
        if night_mode:
            frame = self._apply_clahe(frame)

        # Run inference
        t0 = time.perf_counter()
        results = self.model.predict(
            source=frame,
            conf=confidence_threshold,
            iou=iou_threshold,
            imgsz=640,
            device=self.device,
            verbose=False,
        )
        dt = (time.perf_counter() - t0) * 1000  # ms
        self._inference_times.append(dt)
        if len(self._inference_times) > 100:
            self._inference_times.pop(0)
        self.avg_inference_ms = sum(self._inference_times) / len(self._inference_times)
        self.total_inferences += 1

        # Parse results
        detections: List[DetectionResult] = []
        if not results or len(results) == 0:
            return detections

        r = results[0]
        if r.boxes is None or len(r.boxes) == 0:
            return detections

        h_img, w_img = frame.shape[:2]

        for box in r.boxes:
            cls_id = int(box.cls[0].item())
            conf = float(box.conf[0].item())
            raw_name = self.class_names[cls_id] if cls_id < len(self.class_names) else f"class_{cls_id}"

            # Map class name
            if self.is_custom_model:
                class_name = raw_name
            else:
                # Using pretrained COCO model — map to our classes
                mapped = COCO_DEMO_MAPPING.get(raw_name)
                if mapped is None:
                    continue  # skip non-animal classes
                class_name = mapped

            # Get normalized bbox (center x, center y, width, height)
            xyxy = box.xyxy[0].cpu().numpy()
            x1, y1, x2, y2 = xyxy
            cx = ((x1 + x2) / 2) / w_img
            cy = ((y1 + y2) / 2) / h_img
            bw = (x2 - x1) / w_img
            bh = (y2 - y1) / h_img

            detections.append(DetectionResult(
                class_name=class_name,
                confidence=conf,
                bbox=(cx, cy, bw, bh),
                class_id=cls_id,
            ))

        return detections

    def draw_detections(
        self,
        frame: np.ndarray,
        detections: List[DetectionResult],
    ) -> np.ndarray:
        """Draw bounding boxes and labels on the frame."""
        from backend.config import RISK_LEVELS, RISK_META

        h, w = frame.shape[:2]
        annotated = frame.copy()

        for det in detections:
            # Convert normalized bbox to pixel coords
            cx, cy, bw, bh = det.bbox
            x1 = int((cx - bw / 2) * w)
            y1 = int((cy - bh / 2) * h)
            x2 = int((cx + bw / 2) * w)
            y2 = int((cy + bh / 2) * h)

            # Color by risk level
            risk = RISK_LEVELS.get(det.class_name, "LOW")
            hex_color = RISK_META.get(risk, {}).get("color", "#69f0ae")
            # Convert hex to BGR
            r_val = int(hex_color[1:3], 16)
            g_val = int(hex_color[3:5], 16)
            b_val = int(hex_color[5:7], 16)
            color = (b_val, g_val, r_val)

            # Draw box
            cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)

            # Label
            label = f"{det.class_name} {det.confidence:.0%}"
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 1)
            cv2.rectangle(annotated, (x1, y1 - th - 10), (x1 + tw + 4, y1), color, -1)
            cv2.putText(annotated, label, (x1 + 2, y1 - 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)

        return annotated

    def get_stats(self) -> dict:
        return {
            "model_loaded": self.is_loaded,
            "model_name": self.model_name,
            "device": self.device,
            "is_custom_model": self.is_custom_model,
            "classes": self.class_names,
            "total_inferences": self.total_inferences,
            "avg_inference_ms": round(self.avg_inference_ms, 1),
        }


# Singleton
detector = AnimalDetector()
