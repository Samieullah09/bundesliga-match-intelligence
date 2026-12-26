import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from src.model.elo import outcome_probs, run_elo

SQL = """
SELECT match_id, league_shortcut, season_start_year, kickoff_utc,
       home_team_id, away_team_id, home_goals_ft, away_goals_ft
FROM fact_match
WHERE is_finished AND home_goals_ft IS NOT NULL
ORDER BY kickoff_utc, match_id
"""


def one_hot(result):
    """Actual outcome as (home win, draw, away win)."""
    return (1, 0, 0) if result == 1 else (0, 1, 0) if result == 0.5 else (0, 0, 1)


def brier(pairs):
    """Multi-class Brier score: lower is better."""
    total = sum(sum((p - o) ** 2 for p, o in zip(probs, one_hot(res))) for probs, res in pairs)
    return total / len(pairs)


def fit_draw_scale(train):
    """Pick the draw scale so predicted draws match real draws in training."""
    draws = sum(r["result"] == 0.5 for r in train)
    spread = sum(4 * r["exp_home"] * (1 - r["exp_home"]) for r in train)
    return draws / spread


def main():
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.connect() as conn:
        matches = [dict(r._mapping) for r in conn.execute(text(SQL))]

    best = None
    for k in [10, 15, 20, 25, 30, 40]:
        for bonus in [40, 60, 80, 100, 120]:
            rows = run_elo(matches, k, bonus)
            train = [r for r in rows if r["season"] <= 2018]  # training seasons only
            scale = fit_draw_scale(train)
            score = brier([(outcome_probs(r["exp_home"], scale), r["result"]) for r in train])
            print(f"K={k:>2} bonus={bonus:>3} train Brier={score:.4f}")
            if best is None or score < best[0]:
                best = (score, k, bonus, scale)

    score, k, bonus, scale = best
    print("\nBEST (training only): K =", k, "| home bonus =", bonus, "| draw scale =", round(scale, 3))

    # Final test on 2019-2025, run once with the fixed parameters
    rows = run_elo(matches, k, bonus)
    train = [r for r in rows if r["season"] <= 2018]
    test = [r for r in rows if r["season"] >= 2019]
    model = brier([(outcome_probs(r["exp_home"], scale), r["result"]) for r in test])

    n = len(train)
    base = (sum(r["result"] == 1 for r in train) / n,
            sum(r["result"] == 0.5 for r in train) / n,
            sum(r["result"] == 0 for r in train) / n)
    naive = brier([(base, r["result"]) for r in test])
    print("TEST Brier  Elo model:", round(model, 4), "| naive baseline:", round(naive, 4))


if __name__ == "__main__":
    main()