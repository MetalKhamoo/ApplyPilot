# Phase 1: Architecture & Database Schema

## Scope
- PostgreSQL Docker Compose service (`postgres:16-alpine`)
- FastAPI backend configured via environment variables (`pydantic-settings`)
- Full 18-table SQLAlchemy 2.0 schema with UUID primary keys, foreign keys, timestamps, indexes, and `(source, source_job_id)` deduplication constraint on `jobs`
- Alembic initial migration
- JWT authentication (`POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`)
- Minimal React + TypeScript + Vite + Tailwind dark-theme Login/Register UI
