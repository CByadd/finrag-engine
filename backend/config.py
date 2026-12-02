import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "msme.db"
QDRANT_PATH = DATA_DIR / "qdrant_local"
SCHEMA_PATH = Path(__file__).resolve().parent / "db" / "schema.sql"

OLLAMA_HOST = "http://localhost:11434"
MODEL = "qwen3:8b"
KEEP_ALIVE = "30m"
NUM_CTX_DEFAULT = 4096
NUM_CTX_HEAVY = 8192

EMBED_MODEL = "bge-m3"
TOP_K_FINAL = 6

API_HOST = "0.0.0.0"
API_PORT = 8000
FRONTEND_ORIGIN = "http://localhost:5173"

def connect_db(path=None) -> sqlite3.Connection:
    conn = sqlite3.connect(path or DB_PATH, timeout=30, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

