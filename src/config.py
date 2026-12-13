"""Shared settings for every step of the Night Pulse pipeline."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT / "data"
DB_PATH = DATA_DIR / "nightpulse.db"
MODEL_DIR = ROOT / "models"
SQL_DIR = ROOT / "sql"
TABLEAU_DIR = ROOT / "tableau"

SEED = 7
START = "2025-01-02"
AS_OF = "2026-11-15"          # last night with check-in data
TRAIN_END = "2026-06-01"      # events before this train the forecast; later events test it
