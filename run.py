"""
V2X Animal Detection — Single-Command Entry Point.

Usage:
    python run.py                           # Default: webcam + auto-detect model
    python run.py --source 0                # Webcam
    python run.py --source video.mp4        # Video file
    python run.py --source rtsp://...       # RTSP stream
    python run.py --model models/best.pt    # Specify model
    python run.py --port 8000               # Specify port
"""
import argparse
import os
import sys
import io
import uvicorn

# Fix Windows console encoding for emoji / Unicode output
if sys.stdout.encoding and sys.stdout.encoding.lower() not in ("utf-8", "utf8"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


def main():
    parser = argparse.ArgumentParser(
        description="V2X Animal Detection System — Forest Ghat Highway Monitoring"
    )
    parser.add_argument(
        "--source", type=str, default="0",
        help="Video source: '0' for webcam, file path, or rtsp:// URL"
    )
    parser.add_argument(
        "--model", type=str, default="",
        help="Path to YOLOv8 model weights (.pt file)"
    )
    parser.add_argument(
        "--port", type=int, default=8000,
        help="Server port (default: 8000)"
    )
    parser.add_argument(
        "--host", type=str, default="0.0.0.0",
        help="Server host (default: 0.0.0.0)"
    )
    parser.add_argument(
        "--reload", action="store_true",
        help="Enable auto-reload for development"
    )
    args = parser.parse_args()

    # Set environment variables for the backend config
    os.environ["V2X_VIDEO_SOURCE"] = args.source

    if args.model:
        os.environ["V2X_MODEL_PATH"] = args.model

    print("=" * 60)
    print("  🐾 V2X Animal Detection System")
    print("  Forest Ghat Highway Monitoring")
    print("=" * 60)
    print(f"  Video Source : {args.source}")
    print(f"  Model        : {args.model or 'auto-detect'}")
    print(f"  Server       : http://{args.host}:{args.port}")
    print(f"  Dashboard    : http://localhost:{args.port}")
    print(f"  API Docs     : http://localhost:{args.port}/docs")
    print("=" * 60)

    uvicorn.run(
        "backend.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )


if __name__ == "__main__":
    main()
