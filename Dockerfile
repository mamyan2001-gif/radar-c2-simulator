FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt backend/requirements-dev.txt ./
RUN pip install --no-cache-dir -r requirements.txt -r requirements-dev.txt

COPY backend/ ./backend/
COPY docs/ ./docs/

WORKDIR /app/backend
ENV PYTHONPATH=.
ENV PYTHONUNBUFFERED=1

RUN mkdir -p data/replay data/logs

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/api/health')"

CMD ["python", "main.py", "serve", "--host", "0.0.0.0", "--port", "8080"]
