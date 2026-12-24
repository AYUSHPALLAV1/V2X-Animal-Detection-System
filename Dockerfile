FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=7860 V2X_VIDEO_SOURCE="" HOME=/home/app
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 libgomp1 \
    && rm -rf /var/lib/apt/lists/* && useradd --create-home --uid 1000 app
COPY requirements-dashboard.txt requirements.txt ./
ARG INFERENCE=0
RUN if [ "$INFERENCE" = 1 ]; then \
      pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu && \
      pip install --no-cache-dir -r requirements.txt; \
    else pip install --no-cache-dir -r requirements-dashboard.txt; fi
COPY --chown=app:app backend ./backend
COPY --chown=app:app frontend ./frontend
COPY --chown=app:app run.py ./
RUN mkdir -p data models && chown app:app data models
USER app
EXPOSE 7860
HEALTHCHECK --interval=15s --timeout=5s --start-period=15s CMD python -c "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/api/system/status', timeout=4)"
CMD ["sh","-c","exec python run.py --host 0.0.0.0 --port \"$PORT\" --source \"$V2X_VIDEO_SOURCE\""]
