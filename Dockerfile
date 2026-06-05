# Use official lightweight Python image
FROM python:3.10-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    V2X_VIDEO_SOURCE="data/sample_videos/1488-360.mp4" \
    V2X_MODEL_PATH="models/best.pt" \
    PORT=7860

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

# Expose port — HuggingFace Spaces requires 7860
EXPOSE 7860

# Start command — PORT defaults to 7860 (HF Spaces); override with env var if needed
CMD ["sh", "-c", "python run.py --host 0.0.0.0 --port ${PORT:-7860} --source ${V2X_VIDEO_SOURCE:-data/sample_videos/1488-360.mp4}"]
