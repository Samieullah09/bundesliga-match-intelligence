-- Indexes on the columns used for joins and filters
CREATE INDEX IF NOT EXISTS idx_match_home_kickoff ON fact_match (home_team_id, kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_match_away_kickoff ON fact_match (away_team_id, kickoff_utc);
CREATE INDEX IF NOT EXISTS idx_match_season ON fact_match (league_shortcut, season_start_year, matchday);
CREATE INDEX IF NOT EXISTS idx_goal_match ON fact_goal (match_id);
ANALYZE fact_match;
-- END OF FILE