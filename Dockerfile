# Use official lightweight Python image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    V2X_VIDEO_SOURCE="data/sample_videos/1488-360.mp4" \
    V2X_MODEL_PATH="models/best.pt"

# Set working directory
WORKDIR /app

# Install system dependencies for OpenCV, FFmpeg, and Python compilation
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsm6 \
    libxext6 \
    libgl1-mesa-glx \
    libglib2.0-0 \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy the rest of the application
COPY . .

# Expose port (FastAPI/Uvicorn default)
EXPOSE 8000

# Start command — PORT env var is injected by Render at runtime
CMD ["sh", "-c", "python run.py --host 0.0.0.0 --port ${PORT:-8000} --source ${V2X_VIDEO_SOURCE:-data/sample_videos/1488-360.mp4}"]
