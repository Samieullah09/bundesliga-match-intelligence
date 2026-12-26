import json
import os
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

RAW_DIR = Path("data/raw")

# Compute points from fact_match and save next to the official points
SQL = """
INSERT INTO table_validation
SELECT :league, :season, :team_id, :official, c.pts, c.pts - :official
FROM (
    SELECT COALESCE(SUM(CASE WHEN gf > ga THEN 3 WHEN gf = ga THEN 1 ELSE 0 END), 0) AS pts
    FROM (
        SELECT home_goals_ft AS gf, away_goals_ft AS ga FROM fact_match
        WHERE league_shortcut = :league AND season_start_year = :season AND home_team_id = :team_id
        UNION ALL
        SELECT away_goals_ft, home_goals_ft FROM fact_match
        WHERE league_shortcut = :league AND season_start_year = :season AND away_team_id = :team_id
    ) x
) c
ON CONFLICT (league_shortcut, season_start_year, team_id) DO UPDATE SET
    official_points = EXCLUDED.official_points,
    computed_points = EXCLUDED.computed_points,
    points_diff = EXCLUDED.points_diff
"""


def main():
    rows = []
    for league in ["bl1", "bl2"]:
        for season in range(2010, 2026):
            file = RAW_DIR / f"table_{league}_{season}.json"
            for t in json.loads(file.read_text(encoding="utf-8")):
                rows.append({"league": league, "season": season,
                             "team_id": t["teamInfoId"], "official": t["points"]})

    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.begin() as conn:
        conn.execute(text(SQL), rows)
    print("Rows checked:", len(rows))


if __name__ == "__main__":
    main()