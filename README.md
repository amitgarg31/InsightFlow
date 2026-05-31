# InsightFlow AI

InsightFlow AI is a production-oriented research and decision intelligence platform for company and market analysis.

## Tech stack
- FastAPI
- PostgreSQL
- Redis + Celery
- Qdrant
- Gemini / OpenAI-compatible provider abstraction
- Docker Compose

## Local setup
1. Create environment and install dependencies:
   - `python -m venv .venv`
   - `source .venv/bin/activate`
   - `pip install -e ".[dev]"`
2. Copy env template:
   - `cp .env.example .env`
3. Start platform dependencies:
   - `docker compose up -d postgres redis qdrant minio`
4. Run migrations:
   - `alembic upgrade head`
5. Start API:
   - `uvicorn apps.api.main:app --reload`
6. Start worker:
   - `celery -A apps.worker.celery_app:celery_app worker --loglevel=INFO`

## OpenAPI
- `http://localhost:8000/docs`
- `http://localhost:8000/redoc`

Protected endpoints require:
- `Authorization: Bearer <token>`
- `X-Org-Id: <org_uuid>`

## Core features implemented
- Multi-tenant users/orgs with JWT and RBAC
- Research request creation + async pipeline
- Document upload, parsing, chunking, embeddings, vector indexing
- Multi-agent report generation
- Interactive Q&A with citations
- Metrics, tracing hooks, and CI skeleton
