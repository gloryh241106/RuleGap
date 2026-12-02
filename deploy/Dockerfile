# Ảnh dịch vụ web (architecture 2, 10). Build từ gốc repo:
#   docker compose -f deploy/docker-compose.yml build
FROM python:3.12-slim

# sqlite3: sao lưu bằng ".backup" từ cron (architecture 9.3).
RUN apt-get update \
    && apt-get install -y --no-install-recommends sqlite3 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /srv/app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Phiên bản máy dò: băm rulegap/engine và rulegap/domain, tính lúc build (architecture 10.2).
ARG ENGINE_VERSION=dev
ENV ENGINE_VERSION=${ENGINE_VERSION} \
    DATABASE_PATH=/data/rulegap.db \
    SEED_DIR=/srv/app/seed \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN useradd --system --uid 10001 rulegap \
    && mkdir -p /data /backup \
    && chown rulegap /data /backup
USER rulegap

EXPOSE 8000
# Một tiến trình Uvicorn: bộ chạy và pool tính toán sống trong tiến trình này (architecture 4).
CMD ["uvicorn", "rulegap.web.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
