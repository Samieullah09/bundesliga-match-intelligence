import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from src.model.config import HOME_BONUS, K
from src.model.elo import run_elo
from src.model.fit_elo import SQL

INSERT = """
INSERT INTO elo_rating (team_id, match_id, rating_before, rating_after, k_factor)
VALUES (:team_id, :match_id, :rating_before, :rating_after, :k_factor)
ON CONFLICT (team_id, match_id) DO UPDATE SET
    rating_before = EXCLUDED.rating_before,
    rating_after = EXCLUDED.rating_after,
    k_factor = EXCLUDED.k_factor
"""


def main():
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.begin() as conn:
        matches = [dict(r._mapping) for r in conn.execute(text(SQL))]
        rows = []
        for r in run_elo(matches, K, HOME_BONUS):
            for team, before, after in [
                (r["home_team_id"], r["home_before"], r["home_after"]),
                (r["away_team_id"], r["away_before"], r["away_after"]),
            ]:
                rows.append({"team_id": team, "match_id": r["match_id"],
                             "rating_before": round(before, 2),
                             "rating_after": round(after, 2),
                             "k_factor": round(r["k_eff"], 2)})
        conn.execute(text(INSERT), rows)
    print("Elo rows saved:", len(rows))


if __name__ == "__main__":
    main()