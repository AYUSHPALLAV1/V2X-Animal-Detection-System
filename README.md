---
title: V2X Animal Detection System
emoji: 🐾
colorFrom: green
colorTo: red
sdk: docker
pinned: false
license: mit
app_port: 7860
---

# 🐾 V2X Animal Detection System
## Real-Time Animal Detection on Forest Ghat Highways

A Vehicle-to-Everything (V2X) communication system that detects animals on Indian forest ghat highways using YOLOv8 and broadcasts real-time alerts to drivers. Built for safety on corridors like Bandipur, Wayanad, Valparai, and other Western Ghats routes.

---

## 🏗️ Architecture

```
Camera/Video → YOLOv8 Inference → Temporal Filter → Alert Generator
                                                          ↓
                                              ┌──── WebSocket Broadcast ────→ Driver Dashboard (Audio + Visual)
                                              └──── SQLite Database ────→ Analytics & Reporting
```

## 🚀 Quick Start

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Run the System
```bash
# Default (webcam + pretrained model)
python run.py

# With video file
python run.py --source data/sample_videos/wildlife.mp4

# With RTSP stream
python run.py --source rtsp://camera-ip:554/stream

# Custom port
python run.py --port 9000
```

### 3. Open Dashboard
Navigate to **http://localhost:8000** in your browser.

---

## 🧠 Model Training (Google Colab)

1. Open `colab_training/train_v2x_model.py` in Google Colab
2. Set runtime to **T4 GPU**
3. Run cells sequentially (uploads kaggle.json, downloads datasets, trains 3 phases)
4. Download `best.pt` from Google Drive → place in `models/best.pt`

### Training Phases
| Phase | Epochs | LR | Strategy |
|-------|--------|-----|----------|
| 1 — Head Only | 20 | 0.01 | Backbone frozen, warm up detection head |
| 2 — Full Fine-tune | 80 | 0.001 | All layers trainable, standard augmentation |
| 3 — Polish | 50 | 0.0001 | Heavy augmentation (mosaic, mixup, copy-paste) |

### 9 Target Animal Classes
🐘 Elephant · 🐅 Tiger/Leopard · 🐃 Gaur · 🦌 Deer · 🐗 Wild Boar · 🐻 Sloth Bear · 🐒 Monkey · 🦚 Peacock · 🐍 Reptile

---

## 📁 Project Structure

```
ghat/
├── run.py                      # Single entry point
├── requirements.txt            # Dependencies
├── backend/                    # FastAPI backend
│   ├── main.py                # App + video feed + detection loop
│   ├── config.py              # All configuration
│   ├── database.py            # SQLite + SQLAlchemy
│   ├── models.py              # DB models
│   ├── schemas.py             # Pydantic schemas
│   ├── core/
│   │   ├── websocket_manager.py
│   │   └── event_bus.py
│   ├── services/
│   │   ├── detector.py        # YOLOv8 inference engine
│   │   ├── video_service.py   # Video capture (webcam/file/RTSP)
│   │   ├── alert_service.py   # BSM alert generation
│   │   ├── temporal_filter.py # Sliding window filter
│   │   └── distance_estimator.py
│   └── routers/
│       ├── alerts.py          # /api/alerts + WebSocket
│       ├── detections.py      # /api/detections
│       ├── zones.py           # /api/zones
│       └── analytics.py       # /api/analytics
├── frontend/                   # Dashboard
│   ├── index.html             # Main dashboard
│   ├── analytics.html         # Analytics page
│   ├── css/styles.css         # Dark theme + glassmorphism
│   └── js/                    # Modular JavaScript
├── colab_training/             # Google Colab files
│   ├── train_v2x_model.py     # Full training script
│   └── data.yaml              # Dataset config
├── models/                     # Trained weights
│   └── best.pt                # Place your fine-tuned model here
├── data/
│   └── sample_videos/         # Test videos
└── scripts/
    └── simulate_rtsp.py       # RTSP stream simulator
```

## 🔌 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | GET | Dashboard |
| `/analytics` | GET | Analytics page |
| `/api/alerts` | GET | List alerts |
| `/api/alerts/ws` | WS | WebSocket alert stream |
| `/api/detections` | GET | Detection history |
| `/api/zones` | GET | Monitoring zones |
| `/api/analytics/summary` | GET | System summary |
| `/api/video/feed` | GET | MJPEG video stream |
| `/api/video/source` | POST | Change video source |
| `/api/system/status` | GET | System health |
| `/docs` | GET | Swagger API docs |

## 🛠️ Tech Stack
- **ML:** YOLOv8s (Ultralytics) + PyTorch
- **Backend:** FastAPI + Uvicorn + SQLAlchemy + SQLite
- **Frontend:** Vanilla HTML/CSS/JS + Chart.js + Leaflet.js
- **Real-time:** WebSocket (native FastAPI)
- **Training:** Google Colab T4 GPU

## 📜 License
MIT
