"""
Veyra Platform - Central Database Connection & Session Management
SQLAlchemy 2.0 Engine Configuration, Pool Management, and Transaction Handling.
"""
import logging
from typing import Generator
from contextlib import contextmanager
from sqlalchemy import JSON, create_engine, event, text
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError, OperationalError

from app.config import settings

logger = logging.getLogger("veyra.database")

Base = declarative_base()
JSONDocument = JSON().with_variant(JSONB(), "postgresql")


@compiles(PG_UUID, 'sqlite')
def _sqlite_uuid_text(_type, _compiler, **_kw):
    # A literal UUID declaration has NUMERIC affinity on SQLite: e.g. an all-digit
    # UUID loses leading zeros. Keep SQLAlchemy's hex bind/result processors and
    # store them as text in newly created SQLite schemas. PostgreSQL stays native.
    return 'CHAR(32)'

def create_db_engine(database_url: str | None = None):
    """
    Creates an optimized SQLAlchemy 2.0 Engine.
    Handles PostgreSQL connection pooling with health pre-pings and recycling.
    Supports in-memory/file SQLite for isolated test suites.
    """
    db_url = database_url or settings.DATABASE_URL
    if db_url.startswith("sqlite"):
        sqlite_engine = create_engine(
            db_url,
            connect_args={"check_same_thread": False},
            future=True
        )
        @event.listens_for(sqlite_engine, 'connect')
        def enable_foreign_keys(connection, _record):
            connection.execute('PRAGMA foreign_keys=ON')
        return sqlite_engine

    # PostgreSQL configuration
    return create_engine(
        db_url,
        pool_pre_ping=settings.DB_POOL_PRE_PING,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE,
        future=True,
    )

try:
    engine = create_db_engine()
    SessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        expire_on_commit=False,
        future=True
    )
except Exception as e:
    logger.warning("Could not initialize database engine (%s)", type(e).__name__)
    engine = None
    SessionLocal = None


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI Dependency for request-scoped database sessions.
    Guarantees clean transaction boundaries, rollbacks on unhandled errors,
    and returns connections to the pool.
    """
    if SessionLocal is None:
        raise RuntimeError("Database engine is not initialized. Verify DATABASE_URL or .env settings.")
    
    db: Session = SessionLocal()
    try:
        yield db
    except Exception as e:
        db.rollback()
        logger.debug("Database request rolled back (%s)", type(e).__name__)
        raise
    finally:
        db.close()


@contextmanager
def transactional_session() -> Generator[Session, None, None]:
    """
    Context manager for background workers, CLI tasks, or service scripts.
    Commits automatically on normal block completion, rolls back on any exception.
    """
    if SessionLocal is None:
        raise RuntimeError("Database session factory is not initialized.")
    
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error("Database transaction rolled back (%s)", type(e).__name__)
        raise
    finally:
        session.close()


def check_database_health() -> dict:
    """
    Diagnostic probe to check PostgreSQL connectivity and latency.
    Executes a lightweight 'SELECT 1' test query.
    """
    if engine is None:
        return {"status": "unhealthy", "error": "Engine not configured"}
    
    try:
        with engine.connect() as conn:
            result = conn.execute(text("SELECT 1")).scalar()
            if result == 1:
                return {
                    "status": "healthy",
                    "database": engine.url.database or "veyra",
                    "pool_size": engine.pool.size() if hasattr(engine.pool, "size") else 0,
                    "checked_out": engine.pool.checkedout() if hasattr(engine.pool, "checkedout") else 0
                }
    except (OperationalError, SQLAlchemyError) as err:
        logger.warning("Database health check failed (%s)", type(err).__name__)
        return {"status": "unhealthy", "error": "Database unavailable"}
    except Exception as ex:
        return {"status": "unhealthy", "error": "Database unavailable"}
    
    return {"status": "unknown"}
