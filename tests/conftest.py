"""
Veyra Platform - Pytest Configuration and Test Fixtures
Provides isolated, synthetic-only in-memory test databases and user personas.
Strict rule: NEVER use real patient data for test fixtures.
"""
import os
import sys
import uuid
import pytest
from datetime import datetime, timezone
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.database import Base
from app.models.enums import UserRole, AccountStatus
from app.models.user import User
from app.services.auth import CurrentUser
from app.services.password import hash_password

@pytest.fixture(scope="session")
def engine():
    """Session-scoped SQLite in-memory database engine with foreign key enforcement."""
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        future=True
    )

    # Enable foreign key constraint enforcement in SQLite
    @event.listens_for(test_engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)

@pytest.fixture(scope="function")
def db(engine):
    """Function-scoped database session with automatic transaction cleanup."""
    connection = engine.connect()
    transaction = connection.begin()
    SessionLocal = sessionmaker(bind=connection, expire_on_commit=False, future=True)
    session = SessionLocal()

    # Pre-seed standard synthetic personas for foreign key integrity
    doctor_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000001"),
        email="synth.doctor@veyra-test.org",
        name="Dr. Synthetic Specialist",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.DOCTOR,
        status=AccountStatus.ACTIVE
    )
    radiologist_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000002"),
        email="synth.radiologist@veyra-test.org",
        name="Dr. Synthetic Radiologist",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.RADIOLOGIST,
        status=AccountStatus.ACTIVE
    )
    researcher_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000003"),
        email="synth.researcher@veyra-test.org",
        name="Synthetic AI Researcher",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.RESEARCHER,
        status=AccountStatus.ACTIVE
    )
    student_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000004"),
        email="synth.student@veyra-test.org",
        name="Synthetic Medical Student",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.MEDICAL_STUDENT,
        status=AccountStatus.ACTIVE
    )
    admin_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000009"),
        email="synth.admin@veyra-test.org",
        name="Synthetic System Administrator",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.ADMIN,
        status=AccountStatus.ACTIVE
    )
    patient_user_u = User(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000010"),
        email="synth.patient@veyra-test.org",
        name="Synthetic Patient Account",
        password_hash=hash_password("SynthPass123!"),
        role=UserRole.PATIENT,
        status=AccountStatus.ACTIVE
    )

    session.add_all([doctor_u, radiologist_u, researcher_u, student_u, admin_u, patient_user_u])
    session.commit()

    yield session

    session.close()
    transaction.rollback()
    connection.close()

# -------------------------------------------------------------
# Synthetic User Context Fixtures
# -------------------------------------------------------------

@pytest.fixture
def doctor_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000001"),
        name="Dr. Synthetic Specialist",
        email="synth.doctor@veyra-test.org",
        role=UserRole.DOCTOR
    )

@pytest.fixture
def radiologist_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000002"),
        name="Dr. Synthetic Radiologist",
        email="synth.radiologist@veyra-test.org",
        role=UserRole.RADIOLOGIST
    )

@pytest.fixture
def researcher_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000003"),
        name="Synthetic AI Researcher",
        email="synth.researcher@veyra-test.org",
        role=UserRole.RESEARCHER
    )

@pytest.fixture
def student_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000004"),
        name="Synthetic Medical Student",
        email="synth.student@veyra-test.org",
        role=UserRole.MEDICAL_STUDENT
    )

@pytest.fixture
def admin_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000009"),
        name="Synthetic System Administrator",
        email="synth.admin@veyra-test.org",
        role=UserRole.ADMIN
    )

@pytest.fixture
def patient_user():
    return CurrentUser(
        id=uuid.UUID("a0000000-0000-0000-0000-000000000010"),
        name="Synthetic Patient Account",
        email="synth.patient@veyra-test.org",
        role=UserRole.PATIENT
    )
