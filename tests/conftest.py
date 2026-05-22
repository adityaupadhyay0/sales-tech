import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from aros.database import Base

@pytest.fixture(scope="function")
def db_session():
    """
    Creates a fresh, clean in-memory SQLite database session for each test run.
    """
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    SessionClass = sessionmaker(bind=engine)
    db = SessionClass()
    try:
        yield db
    finally:
        db.close()
