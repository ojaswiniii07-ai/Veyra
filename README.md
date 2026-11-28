# Veyra — Orthopaedic X-Ray Analysis Platform

Veyra is an AI-powered orthopaedic X-ray analysis platform built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.0**, and **Alembic**.

## Features

- **Patient Management** — Secure registration, metadata storage, and consent tracking
- **X-Ray Analysis** — Upload, classify, and AI-analyse orthopaedic X-rays
- **Research Module** — Submission workflows, reference datasets, and de-identified data access
- **Academy** — AI-generated educational case studies with expert review
- **Clinical Reviews** — Radiologist and orthopaedic expert review workflows
- **RBAC & Security** — Role-based access control, password hashing, audit logging, and consent management
- **ML Model Registry** — Track and version AI/ML models used for analysis

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12+, FastAPI |
| Database | PostgreSQL, SQLAlchemy 2.0, Alembic |
| Auth | JWT (HS256), bcrypt password hashing |
| Validation | Pydantic v2 |
| Testing | pytest |

## Quick Start

```bash
# 1. Clone
git clone https://github.com/ojaswiniii07-ai/Veyra.git
cd Veyra

# 2. Create virtual environment
python -m venv .venv
.venv\Scripts\activate  # Windows
# source .venv/bin/activate  # Linux/macOS

# 3. Install dependencies
pip install fastapi uvicorn sqlalchemy[asyncio] psycopg2-binary alembic pydantic python-jose[cryptography] passlib[bcrypt] python-multipart python-dotenv

# 4. Configure environment
cp .env.example .env
# Edit .env with your PostgreSQL credentials

# 5. Run migrations
alembic upgrade head

# 6. Start the server
uvicorn app.main:app --reload --port 8000
```

## API Groups

| Endpoint | Description |
|----------|-------------|
| `/api/v1/patients` | Patient registration and metadata |
| `/api/v1/xrays` | X-ray upload and management |
| `/api/v1/research/submissions` | Research submission workflows |
| `/api/v1/research/datasets` | Reference dataset management |
| `/api/v1/analyses` | AI analysis records |
| `/api/v1/academy/cases` | Educational case studies |
| `/api/v1/academy/references` | Academy reference materials |
| `/api/v1/clinical/reviews` | Clinical expert reviews |
| `/api/v1/models` | ML model registry |
| `/api/v1/admin/audit-logs` | Audit log access (admin only) |

## Testing

```bash
# Run all tests (uses SQLite in-memory — no PostgreSQL required)
python -m pytest tests/ -v
```

## Project Structure

```
veyra/
├── app/
│   ├── main.py              # FastAPI application entry point
│   ├── database.py           # Database engine and session config
│   ├── models/               # SQLAlchemy ORM models
│   ├── schemas/              # Pydantic request/response schemas
│   ├── crud/                 # Data access layer (CRUD operations)
│   ├── services/             # Business logic layer
│   └── routers/              # API route handlers
├── alembic/                  # Database migration scripts
├── database/                 # SQL schema files
├── tests/                    # pytest test suite
├── alembic.ini               # Alembic configuration
└── .env                      # Environment variables (not committed)
```

## Security

- Role-based access control (RBAC) with six roles: patient, researcher, medical_student, doctor, radiologist, administrator
- bcrypt password hashing
- JWT token authentication
- Append-only audit logging
- Consent tracking with withdrawal handling
- De-identification for research data
- Parameterised database queries (SQLAlchemy ORM)

## License

Private — All rights reserved.
