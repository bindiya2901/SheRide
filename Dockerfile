# SheRide — FastAPI + SQLModel API and web client in a single container.
FROM python:3.13-alpine AS builder

RUN echo "os-refresh 2026-02-14" && apk upgrade --no-cache \
    && apk add --no-cache build-base libpq-dev

WORKDIR /build
COPY requirements.txt ./
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.13-alpine AS runtime

RUN echo "os-refresh 2026-02-14" && apk upgrade --no-cache \
    && apk add --no-cache libpq

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/opt/venv/bin:$PATH" \
    PORT=8000

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY backend ./backend
# Root-level compatibility shims (security.py, models.py, database.py, ...) that
# backend modules import directly.
COPY *.py ./
COPY frontend_web ./frontend_web

RUN adduser -D -H -u 10001 sheride && chown -R sheride:sheride /app
USER sheride

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request,os,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:'+os.getenv('PORT','8000')+'/health', timeout=4).status==200 else 1)"

CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
