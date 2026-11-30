FROM node:22-bookworm-slim AS frontend
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-noto-core \
    && rm -rf /var/lib/apt/lists/*
COPY apps/web/package.json apps/web/package-lock.json ./
RUN npm ci
COPY apps/web/index.html apps/web/vite.config.js ./
COPY apps/web/src ./src
RUN npm run build \
    && mkdir -p dist/assets/fonts \
    && cp /usr/share/fonts/truetype/noto/NotoSans-Regular.ttf /usr/share/fonts/truetype/noto/NotoSans-Bold.ttf \
          /usr/share/fonts/truetype/noto/NotoSansTelugu-Regular.ttf /usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf \
          /usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf /usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf dist/assets/fonts/ \
    && cp /usr/share/doc/fonts-noto-core/copyright dist/assets/fonts/LICENSE.txt \
    && cp src/noto.css dist/assets/fonts/noto.css \
    && sed -i 's|</head>|<link rel="stylesheet" href="/assets/fonts/noto.css" /></head>|' dist/index.html

FROM python:3.13-slim-bookworm AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    VISITECHO_MODE=hosted \
    VISITECHO_DB=/data/visitecho.sqlite3 \
    VISITECHO_STATIC_DIR=/app/dist
WORKDIR /app
RUN apt-get update \
    && apt-get install -y --no-install-recommends espeak-ng ffmpeg \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 visitecho \
    && useradd --uid 10001 --gid 10001 --no-create-home visitecho \
    && install -d -m 0750 -o visitecho -g visitecho /data
COPY apps/api/requirements.txt /app/requirements.txt
RUN python -m pip install --no-cache-dir -r requirements.txt
COPY apps/api/app /app/app
COPY --from=frontend /app/dist /app/dist
USER 10001:10001
EXPOSE 8000
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
