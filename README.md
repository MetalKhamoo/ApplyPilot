# ApplyPilot

Personal AI job discovery and application assistant.

> **Status**: Phase 1 — Scaffold, database schema, Alembic initial migration, JWT authentication, and minimal login/register UI.

## Repository Layout

```text
ApplyPilot/
├── backend/          # FastAPI, SQLAlchemy models, Alembic migrations, pytest suite
├── frontend/         # React + TypeScript + Vite + Tailwind CSS UI
├── docs/             # Project documentation
├── docker-compose.yml
├── .env.example
├── .gitignore
├── PROGRESS.md
└── RULES.md
```

## Quick Start (Phase 1)

### 1. Environment Configuration
Copy `.env.example` to `.env` and adjust values if needed:

```bash
cp .env.example .env
```

### 2. Start PostgreSQL
> Note: `docker-compose.yml` maps PostgreSQL to host port `5433` (`POSTGRES_PORT=5433`) to avoid colliding with any local PostgreSQL installation on port `5432`.

```bash
docker compose up -d postgres
```

### 3. Backend Setup & Migrations
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 4. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

### 5. Run Backend Tests
```bash
cd backend
pytest
```
