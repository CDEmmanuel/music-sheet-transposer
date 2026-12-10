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
    # Audiveris 5.11.0 (latest) bundles vulnerable jars and a JRE: swap in patched builds (same major lines).
    && M=https://repo1.maven.org/maven2 && L=/opt/audiveris/lib/app \
    && rm $L/jackson-*.jar $L/commons-io-*.jar $L/itextpdf-*.jar \
    && for j in com/fasterxml/jackson/core/jackson-databind/2.21.7 com/fasterxml/jackson/core/jackson-core/2.21.7 \
               com/fasterxml/jackson/core/jackson-annotations/2.21 commons-io/commons-io/2.20.0 com/itextpdf/itextpdf/5.5.13.3; do \
         curl -fsSL -O --output-dir $L $M/$j/$(basename $(dirname $j))-$(basename $j).jar; done \
    && sed -i -e 's/commons-io-2.16.1/commons-io-2.20.0/' -e 's/itextpdf-5.5.13.2/itextpdf-5.5.13.3/' \
        -e 's/jackson-annotations-2.20\./jackson-annotations-2.21./' -e 's/jackson-core-2.20.0/jackson-core-2.21.7/' \
        -e 's/jackson-databind-2.20.0/jackson-databind-2.21.7/' $L/Audiveris.cfg \
    && curl -fsSL https://cdn.azul.com/zulu/bin/zulu25.38.201-ca-jre25.0.5.1-linux_x64.tar.gz -o /tmp/jre.tgz \
    && rm -rf /opt/audiveris/lib/runtime && mkdir /opt/audiveris/lib/runtime \
    && tar -xzf /tmp/jre.tgz -C /opt/audiveris/lib/runtime --strip-components=1 && rm /tmp/jre.tgz \
    # Audiveris runs Tesseract in legacy mode: needs the full tessdata models, not Debian's/-best/-fast ones.
    && mkdir -p /opt/tessdata \
    && for l in eng vie; do curl -fsSL -o /opt/tessdata/$l.traineddata https://github.com/tesseract-ocr/tessdata/raw/4.1.0/$l.traineddata; done \
    && rm -rf /tmp/a.deb /var/lib/apt/lists/*
WORKDIR /app
COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir --break-system-packages -r backend/requirements.txt \
    && apt-get purge -y python3-pip python3-setuptools python3-wheel python3-pkg-resources && apt-get autoremove -y \
    && rm -rf /var/lib/apt/lists/*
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
