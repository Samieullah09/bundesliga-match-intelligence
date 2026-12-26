from sqlalchemy import text


class DataQualityError(Exception):
    """Raised when at least one ERROR rule fails."""


# (rule name, table, severity, SQL returning the number of bad rows)
CORE_RULES = [
    ("season_has_306_matches", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM (SELECT 1 FROM fact_match GROUP BY league_shortcut, season_start_year "
     "HAVING COUNT(*) <> 306) x"),
    ("team_plays_34_matches", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM (SELECT 1 FROM (SELECT league_shortcut, season_start_year, home_team_id AS team_id "
     "FROM fact_match UNION ALL SELECT league_shortcut, season_start_year, away_team_id FROM fact_match) t "
     "GROUP BY league_shortcut, season_start_year, team_id HAVING COUNT(*) <> 34) x"),
    ("home_team_differs_from_away_team", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM fact_match WHERE home_team_id = away_team_id"),
    ("no_negative_scores", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM fact_match "
     "WHERE LEAST(home_goals_ht, away_goals_ht, home_goals_ft, away_goals_ft) < 0"),
    ("kickoff_inside_season_window", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM fact_match WHERE kickoff_utc < make_date(season_start_year, 7, 1)::timestamptz "
     "OR kickoff_utc >= make_date(season_start_year + 1, 8, 1)::timestamptz"),
    ("goal_match_exists", "fact_goal", "ERROR",
     "SELECT COUNT(*) FROM fact_goal g LEFT JOIN fact_match m USING (match_id) WHERE m.match_id IS NULL"),
    ("points_diff_zero_except_bl2_2010", "table_validation", "ERROR",
     "SELECT COUNT(*) FROM table_validation WHERE points_diff <> 0 "
     "AND NOT (league_shortcut = 'bl2' AND season_start_year = 2010)"),
    ("finished_match_has_final_score", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM fact_match WHERE is_finished AND (home_goals_ft IS NULL OR away_goals_ft IS NULL)"),
    ("matchday_between_1_and_34", "fact_match", "ERROR",
     "SELECT COUNT(*) FROM fact_match WHERE matchday NOT BETWEEN 1 AND 34"),
    ("nine_matches_per_matchday", "fact_match", "WARN",
     "SELECT COUNT(*) FROM (SELECT 1 FROM fact_match GROUP BY league_shortcut, season_start_year, matchday "
     "HAVING COUNT(*) <> 9) x"),
    ("halftime_goals_not_above_fulltime", "fact_match", "WARN",
     "SELECT COUNT(*) FROM fact_match WHERE home_goals_ht > home_goals_ft OR away_goals_ht > away_goals_ft"),
    ("goal_rows_equal_final_score", "fact_goal", "WARN",
     "SELECT COUNT(*) FROM (SELECT m.match_id FROM fact_match m LEFT JOIN fact_goal g USING (match_id) "
     "WHERE m.is_finished GROUP BY m.match_id, m.home_goals_ft, m.away_goals_ft "
     "HAVING COUNT(g.goal_id) <> m.home_goals_ft + m.away_goals_ft) x"),
]

# These run after the Elo and simulation tables are filled
MODEL_RULES = [
    ("elo_never_null", "elo_rating", "ERROR",
     "SELECT COUNT(*) FROM elo_rating WHERE rating_before IS NULL OR rating_after IS NULL"),
    ("elo_between_1000_and_2200", "elo_rating", "ERROR",
     "SELECT COUNT(*) FROM elo_rating WHERE rating_before NOT BETWEEN 1000 AND 2200 "
     "OR rating_after NOT BETWEEN 1000 AND 2200"),
    ("p_title_sums_to_one", "sim_results", "ERROR",
     "SELECT COUNT(*) FROM (SELECT 1 FROM sim_results GROUP BY league_shortcut, season_start_year, "
     "as_of_matchday HAVING ABS(SUM(p_title) - 1) > 0.001) x"),
    ("two_elo_rows_per_finished_match", "elo_rating", "ERROR",
     "SELECT ABS((SELECT COUNT(*) FROM elo_rating) - 2 * "
     "(SELECT COUNT(*) FROM fact_match WHERE is_finished AND home_goals_ft IS NOT NULL))"),
]

INSERT = ("INSERT INTO dq_results (run_id, rule_name, table_name, severity, passed, failed_rows) "
          "VALUES (:run_id, :rule, :table, :severity, :passed, :failed)")


def run_checks(engine, run_id, rules):
    """Run every rule, store the result, then stop if an ERROR rule failed."""
    broken = []
    with engine.begin() as conn:
        for name, table, severity, sql in rules:
            failed = int(conn.execute(text(sql)).scalar())
            conn.execute(text(INSERT), {"run_id": run_id, "rule": name, "table": table,
                                        "severity": severity, "passed": failed == 0,
                                        "failed": failed})
            print(f"{'PASS' if failed == 0 else 'FAIL'} [{severity}] {name}: {failed} bad rows")
            if failed > 0 and severity == "ERROR":
                broken.append(name)
    if broken:  # raised after the commit, so the results are still saved
        raise DataQualityError(", ".join(broken))


def run_core(engine, run_id):
    run_checks(engine, run_id, CORE_RULES)


def run_model(engine, run_id):
    run_checks(engine, run_id, MODEL_RULES)