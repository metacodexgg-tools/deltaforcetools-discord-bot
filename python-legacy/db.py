"""
Database models for the Delta Force admin backend.
Uses SQLite via SQLAlchemy for simplicity.
"""

from sqlalchemy import Column, Integer, String, Text, Boolean, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "deltaforce.db")
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "data", "uploads")

os.makedirs(os.path.join(os.path.dirname(__file__), "data"), exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
Base = declarative_base()
SessionLocal = sessionmaker(bind=engine)


class WeaponBuild(Base):
    __tablename__ = "weapon_builds"

    id = Column(Integer, primary_key=True, autoincrement=True)
    weapon_name = Column(String(100), nullable=False)  # e.g. "CI-19", "AKM", "K416"
    weapon_type = Column(String(50), nullable=False, default="Assault Rifle")  # Rifle, SMG, Shotgun, etc.
    game_mode = Column(String(50), nullable=False)  # "Havoc Warfare" or "Hazard Operations"
    loadout_code = Column(Text, nullable=False)  # The actual code users copy
    tags = Column(String(200), default="")  # comma-separated: "Meta Build,All-Rounder"
    description = Column(Text, default="")  # optional description of the build
    image_url = Column(String(500), default="")  # uploaded image path or external URL
    author = Column(String(100), default="deltaforcetools.gg")
    is_active = Column(Boolean, default=True)  # toggle visibility
    sort_order = Column(Integer, default=0)  # manual ordering


# Create tables
Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
