# ER diagram

Only the foreign keys that exist in the database are drawn. `table_validation` and
`sim_results` are linked to teams by `team_id` but have no foreign key (they are results tables).

```mermaid
erDiagram
    dim_league ||--o{ fact_match : "league_shortcut"
    dim_team ||--o{ fact_match : "home team"
    dim_team ||--o{ fact_match : "away team"
    dim_venue ||--o{ fact_match : "venue_id"
    fact_match ||--o{ fact_goal : "match_id"
    fact_match ||--o{ elo_rating : "match_id"
    dim_team ||--o{ elo_rating : "team_id"
    etl_run_log ||--o{ dq_results : "run_id"

    dim_league {
        varchar league_shortcut PK
        varchar league_name
        smallint tier
    }
    dim_team {
        int team_id PK
        varchar team_name
        varchar short_name
        varchar icon_url
    }
    dim_venue {
        int venue_id PK
        varchar city
        varchar stadium
    }
    fact_match {
        int match_id PK
        varchar league_shortcut FK
        smallint season_start_year
        smallint matchday
        timestamptz kickoff_utc
        int home_team_id FK
        int away_team_id FK
        smallint home_goals_ht
        smallint away_goals_ht
        smallint home_goals_ft
        smallint away_goals_ft
        boolean is_finished
        int attendance
        int venue_id FK
        timestamptz last_update_utc
    }
    fact_goal {
        int goal_id PK
        int match_id FK
        smallint minute
        int scorer_id
        varchar scorer_name
        smallint score_home_after
        smallint score_away_after
        boolean is_penalty
        boolean is_own_goal
        boolean is_overtime
    }
    elo_rating {
        int team_id PK
        int match_id PK
        numeric rating_before
        numeric rating_after
        numeric k_factor
    }
    table_validation {
        varchar league_shortcut PK
        smallint season_start_year PK
        int team_id PK
        int official_points
        int computed_points
        int points_diff
    }
    sim_results {
        varchar league_shortcut PK
        smallint season_start_year PK
        smallint as_of_matchday PK
        int team_id PK
        numeric expected_points
        numeric p_title
        numeric p_top4
        numeric p_relegation
        int n_sims
        timestamptz run_at
    }
    etl_run_log {
        bigint run_id PK
        varchar pipeline_step
        timestamptz started_at
        timestamptz finished_at
        varchar status
        int rows_extracted
        int rows_loaded
        text watermark
        text error_message
    }
    dq_results {
        bigint check_id PK
        bigint run_id FK
        varchar rule_name
        varchar table_name
        varchar severity
        boolean passed
        int failed_rows
        timestamptz checked_at
    }
```
<!-- END OF FILE -->