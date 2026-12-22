"""One-image inference smoke test. No camera, external streams or custom weights."""
import sys
from time import perf_counter
import cv2
from backend.services.detector import AnimalDetector
from backend.config import COCO_DEMO_MAPPING

assert all(k == v for k, v in COCO_DEMO_MAPPING.items())
image = cv2.imread(sys.argv[1])
assert image is not None
model = AnimalDetector()
assert model.load_model("yolov8n.pt", custom_classes=False)
for step in range(3):
    start = perf_counter()
    detections = model.detect(image)
    elapsed = (perf_counter() - start) * 1000
    labels = [d.class_name for d in detections]
    print(f"RESULT step={step} labels={labels} CPU_ms={elapsed:.1f}")
    assert "dog" in labels
