#!/usr/bin/env bash
# Chạy trên máy của đội trước mỗi lần push và triển khai (CONVENTION 3.4, architecture 10.2).
# Một bước trượt thì dừng, không triển khai.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "1/4 ruff format --check"
ruff format --check rulegap tests

echo "2/4 ruff check"
ruff check rulegap tests

echo "3/4 pytest (gồm test_imports.py và kiểm thử 50 triệu)"
python -m pytest -q

echo "4/4 quét chuỗi khóa API trong tệp đã commit"
# Khóa Google AI Studio bắt đầu bằng "AIza"; dòng gán GEMINI_API_KEY có giá trị.
if git grep -nIE 'AIza[0-9A-Za-z_-]{35}|GEMINI_API_KEY=[^[:space:]]+' -- . ':!deploy/predeploy.sh'; then
  echo "Tìm thấy chuỗi giống khóa API. Dừng." >&2
  exit 1
fi
echo "predeploy: đạt"
