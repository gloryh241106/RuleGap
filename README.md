# RuleGap
Finds the gaps in money-transfer rules for fintech risk teams, before fraudsters do.

- Tài liệu: `docs/spec.md`, `docs/hld.md`, `docs/architecture.md`, `CONVENTION.md`, `docs/product-plan.md`.
- Công nghệ: Python 3.12, FastAPI, Jinja2 + HTMX, SQLAlchemy 2.0 + SQLite, Pydantic v2, httpx, Argon2, Docker Compose + Caddy.

## Chạy trên máy

```bash
python3.12 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
set -a; . ./.env; set +a
uvicorn rulegap.web.main:app --reload
```

Kiểm tra trước khi push: `deploy/predeploy.sh`. Triển khai: `deploy/deploy.sh` trên máy chủ (architecture 10).
