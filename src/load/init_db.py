import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"
SCRIPTS = ["01_schema.sql", "02_indexes.sql", "04_views.sql"]


def main():
    """Create tables, indexes and views if they do not exist yet (safe to repeat)."""
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    raw = engine.raw_connection()
    try:
        cursor = raw.cursor()
        for name in SCRIPTS:
            cursor.execute((SQL_DIR / name).read_text(encoding="utf-8"))
            print("Executed", name)
        raw.commit()
    finally:
        raw.close()


if __name__ == "__main__":
    main()
# END OF FILE