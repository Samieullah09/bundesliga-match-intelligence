import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text


def test_known_match_matches_hand_checked_values():
    """Match 72214: Gladbach 2-3 Leverkusen, halftime 0-2, 5 goals (read from raw JSON)."""
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.connect() as conn:
        row = conn.execute(text(
            "SELECT home_goals_ht, away_goals_ht, home_goals_ft, away_goals_ft, "
            "(SELECT COUNT(*) FROM fact_goal WHERE match_id = 72214) "
            "FROM fact_match WHERE match_id = 72214")).one()
        leverkusen_points = conn.execute(text(
            "SELECT points FROM fact_team_match WHERE match_id = 72214 AND team_id = 6")).scalar()
    assert tuple(row) == (0, 2, 2, 3, 5)
    assert leverkusen_points == 3