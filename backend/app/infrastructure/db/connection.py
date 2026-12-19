import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Общий Base с асинхронной частью — один и тот же объект
from app.infrastructure.database import Base

load_dotenv()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/stocks",
)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    # Импорт модели, чтобы они зарегистрировались в Base.metadata
    from app.infrastructure.db import models  # noqa: F401
    Base.metadata.create_all(bind=engine)