"""
V2X Animal Detection System — Configuration
"""
import os
from pathlib import Path

# ──────────────────────────────────────────────
# Paths
# ──────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
BACKEND_DIR = BASE_DIR / "backend"
FRONTEND_DIR = BASE_DIR / "frontend"
MODELS_DIR = BASE_DIR / "models"
DATA_DIR = BASE_DIR / "data"
FRAMES_DIR = DATA_DIR / "captured_frames"

# Ensure directories exist
MODELS_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
FRAMES_DIR.mkdir(parents=True, exist_ok=True)
(DATA_DIR / "sample_videos").mkdir(parents=True, exist_ok=True)

# ──────────────────────────────────────────────
# Database
# ──────────────────────────────────────────────
DATABASE_URL = f"sqlite:///{BACKEND_DIR / 'v2x_alerts.db'}"

# ──────────────────────────────────────────────
# Model Configuration
# ──────────────────────────────────────────────
MODEL_PATH = os.environ.get("V2X_MODEL_PATH", str(MODELS_DIR / "best.pt"))
YOLO_PRETRAINED = "yolov8s.pt"  # fallback if best.pt not found
CONFIDENCE_DAY = 0.50
CONFIDENCE_NIGHT = 0.45
NMS_IOU_THRESHOLD = 0.45
INPUT_SIZE = 640

# ──────────────────────────────────────────────
# Target Animal Classes
# ──────────────────────────────────────────────
ANIMAL_CLASSES = [
    "elephant",
    "tiger_leopard",
    "gaur",
    "deer",
    "wild_boar",
    "sloth_bear",
    "monkey",
    "peacock",
    "reptile",
]

# Risk mapping per animal class
RISK_LEVELS = {
    "elephant": "CRITICAL",
    "tiger_leopard": "CRITICAL",
    "gaur": "HIGH",
    "deer": "HIGH",
    "wild_boar": "HIGH",
    "sloth_bear": "MEDIUM",
    "monkey": "MEDIUM",
    "peacock": "MEDIUM",
    "reptile": "LOW",
}

# Risk-level metadata
RISK_META = {
    "CRITICAL": {
        "color": "#ff1744",
        "audio": "critical",
        "priority": 4,
        "message_template": "⚠️ {animal} detected ~{distance}m ahead! STOP or reduce speed immediately!",
    },
    "HIGH": {
        "color": "#ff9100",
        "audio": "high",
        "priority": 3,
        "message_template": "🟠 {animal} detected ~{distance}m ahead. Reduce speed.",
    },
    "MEDIUM": {
        "color": "#ffd600",
        "audio": "medium",
        "priority": 2,
        "message_template": "🟡 {animal} spotted ~{distance}m ahead. Stay alert.",
    },
    "LOW": {
        "color": "#69f0ae",
        "audio": "low",
        "priority": 1,
        "message_template": "🟢 Small animal ({animal}) on road ~{distance}m ahead.",
    },
}

# ──────────────────────────────────────────────
# Animal Height Priors (meters) — for distance estimation
# ──────────────────────────────────────────────
ANIMAL_HEIGHTS = {
    "elephant": 3.0,
    "tiger_leopard": 0.9,
    "gaur": 1.8,
    "deer": 0.9,
    "wild_boar": 0.7,
    "sloth_bear": 0.85,
    "monkey": 0.5,
    "peacock": 0.4,
    "reptile": 0.15,
}

# Default focal length (pixels) — calibrate for your camera
FOCAL_LENGTH_PX = 800

# ──────────────────────────────────────────────
# Video Source
# ──────────────────────────────────────────────
VIDEO_SOURCE = os.environ.get("V2X_VIDEO_SOURCE", "")  # "0"=webcam, path=file, rtsp://...=RTSP
VIDEO_FPS = 25

# ──────────────────────────────────────────────
# Temporal Filtering
# ──────────────────────────────────────────────
TEMPORAL_WINDOW_SIZE = 5  # frames
TEMPORAL_MIN_HITS = 3  # detections needed in window to confirm

# ──────────────────────────────────────────────
# Server
# ──────────────────────────────────────────────
HOST = "127.0.0.1"
PORT = 8000

# ──────────────────────────────────────────────
# COCO class-ID to our class mapping (for pre-trained YOLOv8)
# Used when running with the pretrained model before fine-tuning
# ──────────────────────────────────────────────
COCO_TO_V2X = {
    0: None,  # person
    14: "bird",      # bird → map to peacock for demo
    15: "cat",       # cat → map to tiger_leopard for demo
    16: "dog",       # dog → skip
    17: "horse",     # horse → map to deer for demo
    18: "sheep",     # sheep → skip
    19: "cow",       # cow → map to gaur for demo
    20: "elephant",  # elephant → elephant
    21: "bear",      # bear → sloth_bear
    22: "zebra",     # zebra → skip
    23: "giraffe",   # giraffe → skip
}

COCO_DEMO_MAPPING = {
    "bird": "peacock",
    "cat": "tiger_leopard",
    "horse": "deer",
    "cow": "gaur",
    "elephant": "elephant",
    "bear": "sloth_bear",
}

# ──────────────────────────────────────────────
# Pre-seeded RSU Zones (Major Ghat Corridors)
# ──────────────────────────────────────────────
SEED_ZONES = [
    {
        "name": "Bandipur-Masinagudi Corridor",
        "latitude": 11.6690,
        "longitude": 76.6330,
        "description": "NH766 through Bandipur Tiger Reserve. Critical elephant & tiger crossing zone.",
        "camera_url": "",
        "is_active": True,
    },
    {
        "name": "Wayanad Ghat Road",
        "latitude": 11.6854,
        "longitude": 76.1320,
        "description": "Wayanad Wildlife Sanctuary corridor. Frequent elephant & gaur crossings.",
        "camera_url": "",
        "is_active": True,
    },
    {
        "name": "Valparai-Athirapally Ghat",
        "latitude": 10.3271,
        "longitude": 76.9510,
        "description": "Anamalai Tiger Reserve stretch. Elephant, gaur, and leopard sightings.",
        "camera_url": "",
        "is_active": True,
    },
    {
        "name": "Nagarhole-Kabini Stretch",
        "latitude": 12.0750,
        "longitude": 76.1530,
        "description": "Nagarhole National Park road. Tiger, leopard, and deer crossings.",
        "camera_url": "",
        "is_active": True,
    },
    {
        "name": "Dandeli-Anshi Ghat",
        "latitude": 15.2440,
        "longitude": 74.6190,
        "description": "Western Ghats biodiversity hotspot. Sloth bear and wild boar zone.",
        "camera_url": "",
        "is_active": True,
    },
    {
        "name": "Sathyamangalam Tiger Reserve Road",
        "latitude": 11.5100,
        "longitude": 77.2380,
        "description": "NH948 segment. Elephant herds and deer crossing reported frequently.",
        "camera_url": "",
        "is_active": True,
    },
]
