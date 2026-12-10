# syntax=docker/dockerfile:1
FROM node:22-slim AS web
WORKDIR /src/frontend-v2
COPY frontend-v2/package*.json ./
RUN npm ci
COPY frontend-v2/ ./
RUN npm run build

FROM ubuntu:24.04
ARG AUDIVERIS_VERSION=5.11.0
ENV DEBIAN_FRONTEND=noninteractive PYTHONUNBUFFERED=1 \
    AUDIVERIS_EXECUTABLE=/opt/audiveris/bin/Audiveris \
    AUDIVERIS_TESSDATA_PATH=/opt/tessdata \
    WEB_DIR=/app/web
# Extract the .deb directly: its postinst only registers desktop menu/mime entries (fails headless).
# ponytail: Audiveris .deb is not checksum-pinned; pin sha256 if supply-chain matters.
RUN apt-get update && apt-get install -y --no-install-recommends \
        python3 python3-pip curl ca-certificates \
        libasound2t64 libgtk-3-0t64 libx11-6 libxext6 libxi6 libxrender1 libxtst6 fontconfig \
    && curl -fsSL -o /tmp/a.deb "https://github.com/Audiveris/audiveris/releases/download/${AUDIVERIS_VERSION}/Audiveris-${AUDIVERIS_VERSION}-ubuntu24.04-x86_64.deb" \
    && dpkg-deb -x /tmp/a.deb / \
    # Audiveris runs Tesseract in legacy mode: needs the full tessdata models, not Debian's/-best/-fast ones.
    && mkdir -p /opt/tessdata \
    && for l in eng vie; do curl -fsSL -o /opt/tessdata/$l.traineddata https://github.com/tesseract-ocr/tessdata/raw/4.1.0/$l.traineddata; done \
    && rm -rf /tmp/a.deb /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r backend/requirements.txt
COPY backend/app backend/app
COPY backend/serve.py backend/serve.py
COPY --from=web /src/frontend-v2/dist web
RUN useradd -m app && chown -R app /app
USER app
WORKDIR /app/backend
EXPOSE 5250
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
    CMD curl -fs http://127.0.0.1:5250/api/v1/health || exit 1
# One worker: review sessions live in process memory.
CMD ["uvicorn", "serve:app", "--host", "0.0.0.0", "--port", "5250", "--workers", "1"]
