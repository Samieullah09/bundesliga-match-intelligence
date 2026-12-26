# Data dictionary

Source of all match data: OpenLigaDB (`getmatchdata`, `getbltable`). Times are stored in UTC.

## dim_league
| Column | Type | Description |
|---|---|---|
| league_shortcut | VARCHAR(10), PK | `bl1` (1. Bundesliga) or `bl2` (2. Bundesliga) |
| league_name | VARCHAR(100) | League name from the API, without the season |
| tier | SMALLINT | 1 or 2 (CHECK) |

## dim_team
| Column | Type | Description |
|---|---|---|
| team_id | INT, PK | `teamId` from the API |
| team_name | VARCHAR(100) | Latest club name |
| short_name | VARCHAR(50) | Short name, can be empty |
| icon_url | VARCHAR(300) | Club badge URL, can be empty |

## dim_venue
| Column | Type | Description |
|---|---|---|
| venue_id | INT, PK | `locationID` from the API |
| city | VARCHAR(100) | City |
| stadium | VARCHAR(150) | Stadium name |

## fact_match
One row per match (9,792 rows).

| Column | Type | Description |
|---|---|---|
| match_id | INT, PK | `matchID` from the API |
| league_shortcut | VARCHAR(10), FK | League |
| season_start_year | SMALLINT | 2024 means season 2024/25 |
| matchday | SMALLINT | 1 to 34 (CHECK) |
| kickoff_utc | TIMESTAMPTZ | Kickoff in UTC |
| home_team_id, away_team_id | INT, FK | Teams; must differ (CHECK) |
| home_goals_ht, away_goals_ht | SMALLINT | Halftime goals, empty if not entered |
| home_goals_ft, away_goals_ft | SMALLINT | Final goals, empty until the match is finished |
| is_finished | BOOLEAN | `matchIsFinished` |
| attendance | INT | Spectators, often empty |
| venue_id | INT, FK | Venue, can be empty |
| last_update_utc | TIMESTAMPTZ | `lastUpdateDateTime` (API gives German local time, converted to UTC) |

UNIQUE: (league_shortcut, season_start_year, home_team_id, away_team_id).

## fact_goal
One row per goal (27,982 rows). Goals of a match are replaced as a set on every load.

| Column | Type | Description |
|---|---|---|
| goal_id | INT, PK | `goalID` from the API |
| match_id | INT, FK | Match |
| minute | SMALLINT | Minute of the goal, can be empty |
| scorer_id, scorer_name | INT, VARCHAR(100) | Scorer |
| score_home_after, score_away_after | SMALLINT | Score right after this goal |
| is_penalty, is_own_goal, is_overtime | BOOLEAN | Goal type; overtime means added time |

## table_validation
| Column | Type | Description |
|---|---|---|
| league_shortcut, season_start_year, team_id | PK | One row per team and season |
| official_points | INT | Points from the API table |
| computed_points | INT | Points rebuilt from `fact_match` |
| points_diff | INT | computed minus official |

## elo_rating
Two rows per finished match (19,584 rows).

| Column | Type | Description |
|---|---|---|
| team_id, match_id | PK, FK | Team and match |
| rating_before | NUMERIC(7,2) | Rating before this match (used for predictions, no leakage) |
| rating_after | NUMERIC(7,2) | Rating after this match |
| k_factor | NUMERIC(5,2) | Effective K after the goal difference multiplier (base K = 15) |

## sim_results
| Column | Type | Description |
|---|---|---|
| league_shortcut, season_start_year, as_of_matchday, team_id | PK | Simulation point and team |
| expected_points | NUMERIC(5,1) | Mean final points over all simulations |
| p_title | NUMERIC(5,4) | Share of simulations finishing first |
| p_top4 | NUMERIC(5,4) | Share finishing in the top 4 |
| p_relegation | NUMERIC(5,4) | Share finishing in the bottom 3 |
| n_sims | INT | Number of simulations (10,000) |
| run_at | TIMESTAMPTZ | When the simulation ran |

## etl_run_log
| Column | Type | Description |
|---|---|---|
| run_id | BIGINT, PK | Identity |
| pipeline_step | VARCHAR(100) | Step name |
| started_at, finished_at | TIMESTAMPTZ | Start and end |
| status | VARCHAR(20) | RUNNING, SUCCESS or FAILED |
| rows_extracted, rows_loaded, watermark | INT, INT, TEXT | Counters, not filled yet |
| error_message | TEXT | Error text if the step failed |

## dq_results
| Column | Type | Description |
|---|---|---|
| check_id | BIGINT, PK | Identity |
| run_id | BIGINT, FK | Run that checked the rule |
| rule_name, table_name | VARCHAR | Rule and the table it checks |
| severity | VARCHAR(10) | ERROR (stops the load) or WARN |
| passed | BOOLEAN | Result |
| failed_rows | INT | Number of bad rows |
| checked_at | TIMESTAMPTZ | Time of the check |

## model_scores and model_calibration
Written by `src/model/calibration.py` for the Model Report Card page.

| Table | Columns |
|---|---|
| model_scores | model (Elo model or Naive baseline), brier |
| model_calibration | bucket (probability range), predicted (mean prediction), actual (observed frequency), n (predictions) |

## Views
| View | Description |
|---|---|
| fact_team_match | Two rows per finished match (one per team) with goals for, against, points and home flag |
| final_table | Season table per league: points, goal difference, goals, position |
| promoted_elo | Elo before promotion and first Bundesliga points of promoted teams |
<!-- END OF FILE -->