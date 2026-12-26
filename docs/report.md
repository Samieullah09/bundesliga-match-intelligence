# Bundesliga Match Intelligence: project report

Author: Samieullah Khan. Code: https://github.com/Samieullah09/bundesliga-match-intelligence

## 1. Summary

The project collects 16 seasons (2010/11 to 2025/26) of 1. and 2. Bundesliga data from the free
OpenLigaDB API, stores it in PostgreSQL, proves the data against the official tables, builds an
Elo rating model with an honest out-of-sample test, simulates seasons with Monte Carlo and shows
everything in a Streamlit dashboard.

| | |
|---|---|
| Matches | 9,792 (32 league-seasons, each exactly 306 matches, all finished) |
| Goal rows | 27,982 |
| Teams | 55 |
| Data quality rules | 16, results stored in `dq_results` |
| Pytest tests | 13 |
| Elo test Brier score (2019-2025) | 0.6147, naive baseline 0.6506 |

## 2. Workflow

API calls (`getmatchdata`, `getbltable`, 1 second pause, cached) are saved as raw JSON in
`data/raw/`. The pipeline (`python -m src.pipeline --mode full`) then runs these steps, each
with a row in `etl_run_log` and up to 3 attempts:

1. create tables, indexes and views (safe to repeat)
2. extract (full mode downloads missing files; incremental mode re-fetches the latest and unfinished seasons)
3. load matches, goals and dimensions with upserts
4. load the validation table (official points vs points rebuilt from matches)
5. data quality rules on the raw data (a failed ERROR rule stops the pipeline)
6. update Elo ratings
7. model report (Brier score, calibration)
8. simulate the latest matchday
9. data quality rules on the model tables

The pipeline was also run on an empty database and built everything by itself.

![etl_run_log](screenshots/etl_run_log.png)

## 3. Schema design

Dimensional model: `dim_league`, `dim_team`, `dim_venue` and the facts `fact_match` and
`fact_goal`, plus `table_validation`, `elo_rating`, `sim_results`, `etl_run_log` and
`dq_results`. Keys, foreign keys and CHECK constraints are in `sql/01_schema.sql`
(matchday between 1 and 34, home team different from away team, no negative scores).
See [er_diagram.md](er_diagram.md) and [data_dictionary.md](data_dictionary.md).

## 4. Data quality and validation

- 16 rules, 15 pass. The one failing WARN rule is `goal_rows_equal_final_score` (see 7).
- A failed ERROR rule stops the load of the model tables. This was tested by turning that WARN
  rule into an ERROR rule: the pipeline stopped with "marts not loaded".
- Validation against the official tables: 31 of 32 league-seasons match exactly. 2. Bundesliga
  2010/11 differs for all 18 teams because the API's table for that season is empty
  (0 matches, 0 points). In that season 1860 Munich (2 points) and Arminia Bielefeld
  (3 points) also had points deducted, which match results cannot show.
- Re-running the pipeline creates no duplicates; row counts stay identical.

![dq_results](screenshots/dq_results.png)
![row_counts](screenshots/row_counts.png)

## 5. Elo model

- Every team starts at 1500; a new team starts at the league average. A promoted team keeps its
  rating from 2. Bundesliga.
- Ratings update in kickoff order with a goal difference multiplier. The rating used for a
  prediction is the rating before the match (pytest proves that future matches and the match
  itself do not change it).
- K and the home bonus were fitted on seasons 2010-2018 only: K = 15, home bonus = 60 points.
  Seasons 2019-2025 were used for testing once.
- Win/draw/loss probabilities come from the rating gap; the draw share was fitted on training seasons.

| Model (test seasons 2019-2025) | Brier score (lower is better) |
|---|---|
| Elo model | 0.6147 |
| Naive baseline (historical home/draw/away rates) | 0.6506 |

Calibration: for balanced matches (predicted 20% to 40%) predicted and actual frequencies are
within about 1 point. For strong favourites the model is overconfident: predictions of 60% to
80% are matched by actual rates of 58% to 75%, and predictions above 80% by 75% to 76%.

![model card](screenshots/dash_model_card.png)

## 6. Simulation

Each run simulates the remaining matches 10,000 times with Poisson goals. Expected goals come
from a linear fit of goal difference on the rating gap (training seasons only). Everything is
vectorised with numpy.

Backtest, 2025/26 as of matchday 24:

- Bayern (88 expected points, final 89) and Dortmund (72, final 73) were predicted correctly.
- Top 4 race: the model gave Hoffenheim and Leverkusen more chance than Leipzig and Stuttgart,
  who finished 3rd and 4th. Elo cannot separate teams that are close in strength.
- Title odds of a dominant favourite are probably too high: ratings stay fixed during the
  simulation and the model is overconfident for strong favourites.

![title race](screenshots/dash_title_race.png)

## 7. Challenges

| Challenge | Solution |
|---|---|
| In older seasons the result type id is 0 and not 1 and 2, so all scores came out empty for 2. Bundesliga 2010 | Results are matched by name (`Endergebnis`, `Halbzeit`), covered by tests |
| The API's official table for 2. Bundesliga 2010/11 is empty | Documented as a validation exception, the rule allows exactly this exception |
| 367 matches (3.7%) have a different number of goal rows than goals in the final score. 264 are missing goal details (633 goals), 103 have extra rows (109) | Kept as a WARN rule; goal-level results are described as undercounted |
| `lastUpdateDateTime` has no time zone | Interpreted as German local time and converted to UTC |
| Attendance is often missing | 2020/21 is compared over the whole season |
| The pipeline wrote its first log row before the log table existed (found when testing on an empty database) | Database objects are created before the first step |
| Matches from two leagues share one rating pool | Documented as a limitation |

## 8. Query performance

Query Q14 (rolling points of the last 5 matches), `EXPLAIN ANALYZE`:

| | Execution time | Plan |
|---|---|---|
| Without indexes | 2.847 ms | Seq Scan on fact_match, twice (9,520 of 9,792 rows removed by the filter each time) |
| With indexes on (team, kickoff) | 0.721 ms | Bitmap Index Scan on idx_match_home_kickoff and idx_match_away_kickoff, then Bitmap Heap Scan (only 75 and 70 pages read) |

![before](screenshots/explain_before.png)
![after](screenshots/explain_after.png)

Adding the indexes made the query about 3.9 times faster (74.7% less time).
The table has only about 10,000 rows, so the absolute times are small.

## 9. Key insights

- Overall, the home team wins 44.0% of finished matches (both leagues). In the 1. Bundesliga the
  home win rate per season ranges from 38.6% (2024/25, the lowest) to 49.0% (2016/17).
- 2020/21, played mostly without fans, had a home win rate of 42.2%, compared with an average of
  44.9% in the other 15 seasons (2.7 points lower). This is a small drop: with 306 matches per
  season the normal random variation of a season's rate is about 2.8 points, and two other
  seasons (2024/25 at 38.6% and 2019/20 at 40.2%) were lower. This data alone does not show a
  clear effect of empty stadiums on home advantage.
- The Elo favourite won 48.2% of test-season matches; 25.4% ended in a draw.
- Bayern reached the highest Elo rating (1973, April 2026). Leverkusen's peak was 1887 in March 2025.
- Elo before promotion has almost no link to a promoted team's first Bundesliga points
  (correlation 0.03, 32 teams).
- Top scorer of 2025/26: H. Kane with 36 goals (10 penalties).

What a decision-maker can use: Elo gives a fair view of relative strength and clearly beats a
naive baseline, but probabilities above 60% should be treated as optimistic, promoted teams
need extra care, and goal-level statistics from 2010 and 2011 are incomplete.

![home](screenshots/dash_home.png)
![home advantage](screenshots/dash_home_advantage.png)

## 10. Limitations

- Incremental mode works at season level, not per match with `lastUpdateDateTime`.
- Ratings stay fixed during a simulation and matches are treated as independent.
- `etl_run_log` does not yet fill `rows_extracted`, `rows_loaded` and `watermark`.
- The top 4 and relegation chances come from a model, they are not predictions of real fixtures.

![data health](screenshots/dash_data_health.png)
<!-- END OF FILE -->