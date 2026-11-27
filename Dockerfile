# One image for both services (hourly monitor + Telegram bot).
# Build and run: see Docs/SETUP.md, or simply `docker compose up -d`.
FROM python:3.12-slim

# git: the daily check-in names the running commit (falls back gracefully).
RUN apt-get update && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Journals, state and logs go to a volume, never into the image.
ENV MONITOR_DATA_DIR=/data \
    MPLCONFIGDIR=/tmp/matplotlib \
    PYTHONUNBUFFERED=1
RUN useradd --create-home --uid 1000 monitor && mkdir -p /data && chown monitor /data
USER monitor
VOLUME ["/data"]

CMD ["python", "docker/hourly.py"]
