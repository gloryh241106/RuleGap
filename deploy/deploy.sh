#!/usr/bin/env bash
# Chạy trên máy chủ, trong /opt/rulegap (architecture 10.2). Không chạy sau 23:59:59 03/12/2026.
set -euo pipefail
cd "$(dirname "$0")/.."

git pull --ff-only
# Phiên bản máy dò: băm mã nguồn engine/ và domain/; đổi thì các lần chạy mẫu được tính lại (N2.3).
ENGINE_VERSION="$(git ls-files -s rulegap/engine rulegap/domain | sha256sum | cut -c1-12)"
export ENGINE_VERSION
set -a; . ./.env; set +a

cd deploy
docker compose build
docker compose up -d
sleep 5
curl -fsS -m 10 "https://${DOMAIN}/health" && echo " health ok (ENGINE_VERSION=${ENGINE_VERSION})"
