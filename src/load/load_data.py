import json
import os
from src.transform.parse import extract_scores
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

RAW_DIR = Path("data/raw")


def upsert(conn, table, rows, key):
    """Insert rows; update them if the key already exists."""
    if not rows:
        return
    cols = list(rows[0])
    names = ", ".join(cols)
    params = ", ".join(f":{c}" for c in cols)
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for c in cols if c != key)
    sql = f"INSERT INTO {table} ({names}) VALUES ({params}) ON CONFLICT ({key}) DO UPDATE SET {updates}"
    conn.execute(text(sql), rows)


def main():
    leagues, teams, venues, matches, goals = {}, {}, {}, {}, {}

    # Read files season by season so the latest team name wins
    for season in range(2010, 2026):
        for league in ["bl1", "bl2"]:
            file = RAW_DIR / f"{league}_{season}.json"
            for m in json.loads(file.read_text(encoding="utf-8")):
                leagues[league] = {
                    "league_shortcut": league,
                    "league_name": m["leagueName"].rsplit(" ", 1)[0],
                    "tier": 1 if league == "bl1" else 2,
                }

                for t in (m["team1"], m["team2"]):
                    teams[t["teamId"]] = {
                        "team_id": t["teamId"],
                        "team_name": t["teamName"],
                        "short_name": t["shortName"],
                        "icon_url": t["teamIconUrl"],
                    }

                venue_id = None
                loc = m.get("location")
                if loc:
                    venue_id = loc["locationID"]
                    venues[venue_id] = {
                        "venue_id": venue_id,
                        "city": loc["locationCity"],
                        "stadium": loc["locationStadium"],
                    }

                finished = m["matchIsFinished"]
                ht, ft = extract_scores(m)

                matches[m["matchID"]] = {
                    "match_id": m["matchID"],
                    "league_shortcut": league,
                    "season_start_year": season,
                    "matchday": m["group"]["groupOrderID"],
                    "kickoff_utc": m["matchDateTimeUTC"],
                    "home_team_id": m["team1"]["teamId"],
                    "away_team_id": m["team2"]["teamId"],
                    "home_goals_ht": ht.get("pointsTeam1"),
                    "away_goals_ht": ht.get("pointsTeam2"),
                    "home_goals_ft": ft.get("pointsTeam1"),
                    "away_goals_ft": ft.get("pointsTeam2"),
                    "is_finished": finished,
                    "attendance": m.get("numberOfViewers"),
                    "venue_id": venue_id,
                    "last_update_utc": m.get("lastUpdateDateTime"),
                }

                for g in m["goals"]:
                    if g["scoreTeam1"] is None or g["scoreTeam2"] is None:
                        continue  # score columns are required
                    goals[g["goalID"]] = {
                        "goal_id": g["goalID"],
                        "match_id": m["matchID"],
                        "minute": g["matchMinute"],
                        "scorer_id": g["goalGetterID"],
                        "scorer_name": g["goalGetterName"],
                        "score_home_after": g["scoreTeam1"],
                        "score_away_after": g["scoreTeam2"],
                        "is_penalty": bool(g["isPenalty"]),
                        "is_own_goal": bool(g["isOwnGoal"]),
                        "is_overtime": bool(g["isOvertime"]),
                    }

    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))

    with engine.begin() as conn:  # one transaction: all or nothing
        # lastUpdateDateTime has no timezone, it is German local time
        conn.execute(text("SET LOCAL TIME ZONE 'Europe/Berlin'"))
        upsert(conn, "dim_league", list(leagues.values()), "league_shortcut")
        upsert(conn, "dim_team", list(teams.values()), "team_id")
        upsert(conn, "dim_venue", list(venues.values()), "venue_id")
        upsert(conn, "fact_match", list(matches.values()), "match_id")

        # Replace goals of each match as a set
        conn.execute(text("DELETE FROM fact_goal WHERE match_id = :match_id"),
                     [{"match_id": i} for i in matches])
        upsert(conn, "fact_goal", list(goals.values()), "goal_id")

    print("Teams:", len(teams), "Matches:", len(matches), "Goals:", len(goals))


if __name__ == "__main__":
    main()
