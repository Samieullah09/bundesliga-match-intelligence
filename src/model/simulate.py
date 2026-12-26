import os
import sys
from datetime import datetime, timezone

import numpy as np
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from src.model.config import HOME_BONUS, K
from src.model.elo import run_elo
from src.model.fit_elo import SQL

N_SIMS = 10000

INSERT = """
INSERT INTO sim_results (league_shortcut, season_start_year, as_of_matchday, team_id,
    expected_points, p_title, p_top4, p_relegation, n_sims, run_at)
VALUES (:league, :season, :matchday, :team_id,
    :expected_points, :p_title, :p_top4, :p_relegation, :n_sims, :run_at)
ON CONFLICT (league_shortcut, season_start_year, as_of_matchday, team_id) DO UPDATE SET
    expected_points = EXCLUDED.expected_points, p_title = EXCLUDED.p_title,
    p_top4 = EXCLUDED.p_top4, p_relegation = EXCLUDED.p_relegation,
    n_sims = EXCLUDED.n_sims, run_at = EXCLUDED.run_at
"""


def fit_goal_model(matches):
    """Fit goal difference vs rating gap on training seasons (2010-2018) only."""
    rows = run_elo(matches, K, HOME_BONUS)
    gap, diff, total = [], [], []
    for m, r in zip(matches, rows):
        if m["season_start_year"] <= 2018:
            gap.append(r["home_before"] + HOME_BONUS - r["away_before"])
            diff.append(m["home_goals_ft"] - m["away_goals_ft"])
            total.append(m["home_goals_ft"] + m["away_goals_ft"])
    slope, intercept = np.polyfit(gap, diff, 1)
    return slope, intercept, float(np.mean(total))


def simulate(conn, league, season, matchday, model, rng):
    """Simulate the rest of a season N_SIMS times and return one dict per team."""
    slope, intercept, avg_total = model
    params = {"l": league, "s": season}
    fixtures = conn.execute(text("""
        SELECT matchday, home_team_id, away_team_id, home_goals_ft, away_goals_ft, kickoff_utc
        FROM fact_match WHERE league_shortcut = :l AND season_start_year = :s
        ORDER BY kickoff_utc"""), params).mappings().all()

    teams = sorted({f["home_team_id"] for f in fixtures})
    idx = {t: i for i, t in enumerate(teams)}
    n_t = len(teams)

    # Table so far, from matches already played
    pts, gd, gf = np.zeros(n_t), np.zeros(n_t), np.zeros(n_t)
    cutoff = None
    remaining = []
    for f in fixtures:
        if f["matchday"] <= matchday and f["home_goals_ft"] is not None:
            h, a = idx[f["home_team_id"]], idx[f["away_team_id"]]
            hg, ag = f["home_goals_ft"], f["away_goals_ft"]
            pts[h] += 3 if hg > ag else 1 if hg == ag else 0
            pts[a] += 3 if ag > hg else 1 if hg == ag else 0
            gd[h] += hg - ag
            gd[a] += ag - hg
            gf[h] += hg
            gf[a] += ag
            cutoff = f["kickoff_utc"]
        elif f["matchday"] > matchday:
            remaining.append(f)

    # Latest Elo rating of every team at that moment
    rated = conn.execute(text("""
        SELECT DISTINCT ON (e.team_id) e.team_id, e.rating_after
        FROM elo_rating e JOIN fact_match m USING (match_id)
        WHERE m.kickoff_utc <= :cutoff
        ORDER BY e.team_id, m.kickoff_utc DESC"""), {"cutoff": cutoff}).all()
    rating = {r[0]: float(r[1]) for r in rated}

    n_r = len(remaining)
    hi = np.array([idx[f["home_team_id"]] for f in remaining], dtype=int)
    ai = np.array([idx[f["away_team_id"]] for f in remaining], dtype=int)
    gap = np.array([rating[f["home_team_id"]] + HOME_BONUS - rating[f["away_team_id"]]
                    for f in remaining])

    # Expected goals of each side
    exp_diff = slope * gap + intercept
    lam_home = np.clip((avg_total + exp_diff) / 2, 0.2, None)
    lam_away = np.clip((avg_total - exp_diff) / 2, 0.2, None)

    # All simulations at once (no Python loop over simulations)
    hg = rng.poisson(lam_home, size=(N_SIMS, n_r))
    ag = rng.poisson(lam_away, size=(N_SIMS, n_r))
    home_pts = 3 * (hg > ag) + (hg == ag)
    away_pts = 3 * (ag > hg) + (hg == ag)

    home_map = np.zeros((n_r, n_t))
    away_map = np.zeros((n_r, n_t))
    home_map[np.arange(n_r), hi] = 1
    away_map[np.arange(n_r), ai] = 1

    final_pts = pts + home_pts @ home_map + away_pts @ away_map
    final_gd = gd + (hg - ag) @ home_map + (ag - hg) @ away_map
    final_gf = gf + hg @ home_map + ag @ away_map

    # Rank by points, goal difference, goals scored (tiny noise breaks exact ties)
    score = final_pts * 1_000_000 + (final_gd + 300) * 1000 + final_gf
    score = score + rng.random(score.shape) * 0.5
    rank = (-score).argsort(axis=1).argsort(axis=1)  # 0 = first place

    now = datetime.now(timezone.utc)
    return [{
        "league": league, "season": season, "matchday": matchday, "team_id": t,
        "expected_points": round(float(final_pts[:, i].mean()), 1),
        "p_title": round(float((rank[:, i] == 0).mean()), 4),
        "p_top4": round(float((rank[:, i] < 4).mean()), 4),
        "p_relegation": round(float((rank[:, i] >= n_t - 3).mean()), 4),
        "n_sims": N_SIMS, "run_at": now,
    } for t, i in idx.items()]


def main(league="bl1", season=2025, matchdays=range(1, 34)):
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    rng = np.random.default_rng(42)  # fixed seed: same result every run

    with engine.begin() as conn:
        matches = [dict(r._mapping) for r in conn.execute(text(SQL))]
        model = fit_goal_model(matches)
        print("Goal model (slope, intercept, avg goals):", [round(x, 3) for x in model])

        for md in matchdays:
            rows = simulate(conn, league, season, md, model, rng)
            conn.execute(text(INSERT), rows)
            print("matchday", md, "done | p_title sums to",
                  round(sum(r["p_title"] for r in rows), 4))


if __name__ == "__main__":
    args = sys.argv[1:]
    main(args[0] if args else "bl1",
         int(args[1]) if len(args) > 1 else 2025,
         [int(args[2])] if len(args) > 2 else range(1, 34))