import os
import logging
from dotenv import load_dotenv
from sqlmodel import SQLModel, Session, create_engine
from sqlalchemy.exc import OperationalError

load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
load_dotenv()

logger = logging.getLogger("sheride.database")

PRIMARY_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:290106@localhost:5432/sheride_db",
)
FALLBACK_SQLITE_URL = "sqlite:///sheride.db"

def get_engine():
    try:
        if "sqlite" in PRIMARY_DATABASE_URL:
            eng = create_engine(PRIMARY_DATABASE_URL, connect_args={"check_same_thread": False})
        else:
            eng = create_engine(PRIMARY_DATABASE_URL, pool_pre_ping=True)
            # Test connection
            with eng.connect():
                pass
        return eng
    except Exception as e:
        logger.warning(f"Could not connect to PostgreSQL ({e}). Falling back to local SQLite ({FALLBACK_SQLITE_URL}).")
        return create_engine(FALLBACK_SQLITE_URL, connect_args={"check_same_thread": False})

engine = get_engine()

def get_session():
    with Session(engine) as session:
        yield session

def create_db_tables():
    SQLModel.metadata.create_all(engine)
