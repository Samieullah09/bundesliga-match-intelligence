import argparse
import os
import time

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from src.extract import fetch_data
from src.load import init_db, load_data, load_validation
from src.load.run_log import logged_step
from src.model import calibration, save_elo, simulate
from src.quality.rules import DataQualityError, run_core, run_model

RETRIES = 3
LATEST_SQL = """
SELECT season_start_year, MAX(matchday) FROM fact_match
WHERE league_shortcut = 'bl1' AND is_finished
  AND season_start_year = (SELECT MAX(season_start_year) FROM fact_match
                           WHERE league_shortcut = 'bl1' AND is_finished)
GROUP BY season_start_year
"""


def run_step(engine, name, func, *args, with_run_id=False):
    """Run one step with a log row per attempt, up to 3 attempts."""
    for attempt in range(1, RETRIES + 1):
        try:
            with logged_step(engine, name) as run_id:
                if with_run_id:
                    return func(engine, run_id, *args)
                return func(*args)
        except DataQualityError as error:
            # retrying cannot fix bad data, so stop right away
            raise SystemExit(f"Data quality failed, marts not loaded: {error}")
        except Exception as error:
            print(f"{name} failed (attempt {attempt}/{RETRIES}): {error}")
            time.sleep(2)
    raise SystemExit(f"Step {name} failed after {RETRIES} attempts")


def latest_target(engine):
    """Latest season and matchday of the 1. Bundesliga (capped at 33, so games remain to simulate)."""
    with engine.connect() as conn:
        season, matchday = conn.execute(text(LATEST_SQL)).one()
    return int(season), min(int(matchday), 33)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=["full", "incremental"], default="full")
    args = parser.parse_args()

    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))

    init_db.main()  # tables must exist before the first log row is written
    run_step(engine, "extract", fetch_data.main, args.mode)
    run_step(engine, "load_matches", load_data.main)
    run_step(engine, "load_validation", load_validation.main)
    run_step(engine, "quality_core", run_core, with_run_id=True)  # ERROR here stops the marts
    run_step(engine, "update_elo", save_elo.main)
    run_step(engine, "model_report", calibration.main)
    season, matchday = latest_target(engine)
    run_step(engine, "simulate_latest", simulate.main, "bl1", season, [matchday])
    run_step(engine, "quality_model", run_model, with_run_id=True)


if __name__ == "__main__":
    main()
# END OF FILE