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

## Run the dashboard locally

Use Python 3.12 and a clean checkout. In PowerShell run

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dashboard.txt
.\.venv\Scripts\python -m unittest test_dashboard
.\.venv\Scripts\python run.py
```

Open http://127.0.0.1:8000/ for the dashboard, /analytics for the charts and /api/system/status for the service state. A fresh database starts with six zones and no real detections. The default does not activate a camera. Do not expose the development API publicly.

## Video inference

Install requirements.txt in a separate environment for full inference. Provide a trusted YOLO checkpoint and a permitted local video. Run `python run.py --source sample.mp4 --model models/best.pt`. Use `--source 0` only when you intend to enable the webcam. If weights are missing the application may try to fetch a pretrained model. Use local files to avoid disclosing stream credentials.

The offline checks cover dashboard routes and invalid source handling. No measured field performance, class recall or alert latency is claimed. Training assets and recordings are not bundled.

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

## Docker deployment

Build from the root and start the dashboard on loopback. The container runs as a non-root user. No camera is opened and no footage is bundled.

```sh
docker build -t v2x-dashboard .
docker run --rm -p 127.0.0.1:7860:7860 v2x-dashboard
```

Visit http://127.0.0.1:7860/ and check http://127.0.0.1:7860/api/system/status. The default build is dashboard-only. To install the model runtime, use `docker build --build-arg INFERENCE=1 -t v2x-inference .` and mount a trusted local model and authorized video read-only. Set V2X_VIDEO_SOURCE and V2X_MODEL_PATH to their absolute paths inside the container. Keep the service private. No remote deployment or field readiness is implied.

## CPU detector check

With the inference requirements installed, run `python check_detector.py path/to/dog.jpg` on the [PyTorch sample image](https://github.com/pytorch/hub/blob/master/images/dog.jpg). The configured fallback is YOLOv8s. Its original COCO animal labels are preserved. A generic cat detection is not evidence of a tiger or leopard.

In [one GitHub Actions run](https://github.com/AYUSHPALLAV1/V2X-Animal-Detection-System/actions/runs/51651676462) the default detector returned dog on three passes of the same image. The first pass took 311 ms, followed by 195 and 190 ms on that runner. A separate YOLOv8n run missed the image at the same threshold. Repeated timing of one image does not establish wildlife recall, accuracy or real-time alert performance.
