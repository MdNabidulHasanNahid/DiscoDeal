"""Database connection. SQLAlchemy builds safe, parameterised queries (protects against SQL injection)."""
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from backend.config import get_settings

settings = get_settings()

if settings.DATABASE_URL:
    db_url = settings.DATABASE_URL
else:
    # URL.create handles special characters in the password for us
    db_url = URL.create(
        "mysql+pymysql",
        username=settings.DB_USER,
        password=settings.DB_PASSWORD,
        host=settings.DB_HOST,
        port=settings.DB_PORT,
        database=settings.DB_NAME,
        query={"charset": "utf8mb4"},
    )

_connect_args = {"check_same_thread": False} if str(db_url).startswith("sqlite") else {}
engine = create_engine(db_url, pool_pre_ping=True, pool_recycle=1800, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI dependency: one database session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
