import os

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

from src.model.config import DRAW_SCALE, HOME_BONUS, K
from src.model.elo import outcome_probs, run_elo
from src.model.fit_elo import SQL, brier, one_hot


def main():
    load_dotenv()
    engine = create_engine(os.getenv("DATABASE_URL"))
    with engine.connect() as conn:
        matches = [dict(r._mapping) for r in conn.execute(text(SQL))]

    rows = run_elo(matches, K, HOME_BONUS)
    train = [r for r in rows if r["season"] <= 2018]
    test = [r for r in rows if r["season"] >= 2019]

    # One (probability, did it happen) pair for each outcome of each match
    pairs = []
    for r in test:
        probs = outcome_probs(r["exp_home"], DRAW_SCALE)
        pairs += list(zip(probs, one_hot(r["result"])))
    df = pd.DataFrame(pairs, columns=["p", "hit"])
    df["bucket"] = pd.cut(df["p"], bins=[i / 10 for i in range(11)], include_lowest=True)
    cal = df.groupby("bucket", observed=True).agg(
        predicted=("p", "mean"), actual=("hit", "mean"), n=("p", "size")).reset_index()
    cal["bucket"] = cal["bucket"].astype(str)
    print(cal.round(3))

    # Brier: Elo model vs naive baseline
    n = len(train)
    base = (sum(r["result"] == 1 for r in train) / n,
            sum(r["result"] == 0.5 for r in train) / n,
            sum(r["result"] == 0 for r in train) / n)
    scores = pd.DataFrame({
        "model": ["Elo model", "Naive baseline"],
        "brier": [
            brier([(outcome_probs(r["exp_home"], DRAW_SCALE), r["result"]) for r in test]),
            brier([(base, r["result"]) for r in test]),
        ],
    })
    print(scores.round(4))

    cal.to_sql("model_calibration", engine, if_exists="replace", index=False)
    scores.to_sql("model_scores", engine, if_exists="replace", index=False)


if __name__ == "__main__":
    main()