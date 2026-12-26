# Bundesliga Match Intelligence

Elo ratings, Monte Carlo season simulations and the truth about home advantage, built on
16 seasons (2010/11 to 2025/26) of 1. and 2. Bundesliga data from the free
[OpenLigaDB](https://api.openligadb.de/) API.

## What it does

1. Collects matches, goals and official tables from the API into raw JSON files.
2. Loads them into PostgreSQL (dimensional model with keys and constraints).
3. Rebuilds every league table from raw matches and checks it against the official table.
4. Builds an Elo rating model, tested honestly on seasons the model never saw.
5. Simulates the rest of a season 10,000 times for title, top 4 and relegation chances.
6. Shows everything in a Streamlit dashboard that reads SQL only.

## Key numbers

| | |
|---|---|
| Matches loaded | 9,792 (32 league-seasons of exactly 306 matches) |
| Goal rows | 27,982 |
| Teams | 55 |
| Data quality rules | 16 (12 on the raw data, 4 on the model tables) |
| Pytest tests | 13 |
| Elo model, Brier score on test seasons 2019-2025 | 0.6147 (naive baseline: 0.6506) |
| Fitted parameters (seasons 2010-2018 only) | K = 15, home bonus = 60 rating points |
| Simulations per run | 10,000 |

## Project structure

```text
docker-compose.yml     PostgreSQL for a clean setup
.env.example           copy to .env and set the database URL
requirements.txt
sql/
  01_schema.sql        tables, keys, constraints
  02_indexes.sql       indexes
  03_analysis_queries.sql   all 18 analysis queries
  04_views.sql         helper views used by queries and the app
src/
  extract/             API calls, raw files
  transform/           result parsing
  load/                database setup, upserts, run log
  quality/             data quality rules
  model/               Elo, backtest, simulation
  pipeline.py          one command for everything
app/                   Streamlit dashboard (7 pages)
tests/                 pytest tests
```

## Setup

Requirements: Python 3.10+, PostgreSQL 16 (or Docker).

```bash
git clone https://github.com/Samieullah09/bundesliga-match-intelligence.git
cd bundesliga-match-intelligence
python -m venv venv
venv\Scripts\activate          # Windows (on Mac/Linux: source venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env         # then edit DATABASE_URL if needed
docker compose up -d           # skip if you use a local PostgreSQL
```

Create an empty database called `capstone` (done automatically by docker compose).

## Run

```bash
python -m src.pipeline --mode full          # first run: ~3 minutes, downloads 64 files
python -m src.pipeline --mode incremental   # later runs: refreshes only the latest or unfinished seasons
streamlit run app/main.py                   # dashboard on http://localhost:8501
python -m pytest tests -v                   # 13 tests
```

## Pipeline

Steps: create database objects, extract, load matches, load validation, data quality
checks, update Elo, model report, simulation, model quality checks.

- **Raw layer:** every API response is saved under `data/raw/`; the database can be rebuilt
  from these files without calling the API again.
- **Idempotent:** loads use `INSERT ... ON CONFLICT`; goals of a match are replaced as a set in
  one transaction. Running the pipeline twice gives identical row counts.
- **Run log:** every step writes a row to `etl_run_log` (status, start, end, error).
- **Retries:** each step is tried up to 3 times.
- **Data quality:** 16 rules stored in `dq_results`. A failed ERROR rule stops the pipeline
  before the Elo and simulation tables are loaded. WARN rules are only recorded.
- **Clean start:** tested on an empty database; the pipeline creates everything it needs.

## Data model

Dimensions: `dim_league`, `dim_team`, `dim_venue`.
Facts: `fact_match`, `fact_goal`.
Validation and model tables: `table_validation`, `elo_rating`, `sim_results`.
Pipeline tables: `etl_run_log`, `dq_results`.
Views: `fact_team_match` (two rows per match), `final_table`, `promoted_elo`.

## Findings

- **Validation:** 31 of 32 league-seasons match the official table exactly. The API's table
  for 2. Bundesliga 2010/11 is empty (0 matches), so all 18 teams differ there. In that season
  1860 Munich (2 points) and Arminia Bielefeld (3 points) had points deducted, which the match
  data cannot show.
- **Goal details:** 367 of 9,792 finished matches (3.7%) have a different number of goal rows
  than goals in the final score. Most are matches where the goal list was never entered, mainly
  in 2. Bundesliga 2010 and 2011. Goal-level results (scorers, 15 minute buckets, late goals)
  undercount in those seasons.
- **Elo model:** beats the naive baseline (Brier 0.6147 vs 0.6506) and is well calibrated for
  balanced matches. It is overconfident for strong favourites (predicted above 60%).
- **Promoted teams:** Elo before promotion has almost no link (correlation 0.03, 32 teams) with
  first-season Bundesliga points.
- **Simulation backtest (2025/26, as of matchday 24):** the champion and runner-up were
  correct, but the top 4 race was not: Hoffenheim and Leverkusen were rated more likely than
  Leipzig and Stuttgart. Title odds of dominant favourites are probably overstated because
  ratings stay fixed during the simulation.
- **Query performance:** the rolling form query (Q14) took 2.847 ms before and
  0.721 ms after adding indexes (`EXPLAIN ANALYZE`).

## Limitations

- Incremental mode works at season level (the latest and unfinished seasons are re-fetched), not
  per match using `lastUpdateDateTime`.
- A promoted team keeps the Elo rating it earned in 2. Bundesliga; the two leagues are linked
  only through promoted and relegated teams.
- Home advantage in 2020/21 is compared over the whole season, because attendance is often
  missing in the data.

## Dashboard pages

Time Machine (table as of any matchday), Team Profile, Match Predictor, Title Race,
Home Advantage, Model Report Card, Data Health.

<!-- END OF FILE -->