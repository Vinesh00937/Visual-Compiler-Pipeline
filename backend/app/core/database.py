"""SQLite compilation history (SQLAlchemy)."""
from __future__ import annotations
import os
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Boolean
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime, timezone

DB_PATH = os.environ.get("VCP_DB", os.path.join(os.path.dirname(__file__), "..", "..", "history.db"))
engine = create_engine(f"sqlite:///{os.path.abspath(DB_PATH)}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class Compilation(Base):
    __tablename__ = "compilations"
    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    source = Column(Text, nullable=False)
    success = Column(Boolean, default=False)
    tokens = Column(Integer, default=0)
    errors = Column(Integer, default=0)
    warnings = Column(Integer, default=0)
    tac_instructions = Column(Integer, default=0)
    optimized_instructions = Column(Integer, default=0)
    compile_time_ms = Column(Integer, default=0)
    result_json = Column(Text, default="{}")


Base.metadata.create_all(engine)
