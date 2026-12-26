-- Helper views used by the analysis queries and the Streamlit app
CREATE OR REPLACE VIEW fact_team_match AS
SELECT match_id, league_shortcut, season_start_year, matchday, kickoff_utc,
       home_team_id AS team_id, TRUE AS is_home,
       home_goals_ft AS gf, away_goals_ft AS ga,
       CASE WHEN home_goals_ft > away_goals_ft THEN 3
            WHEN home_goals_ft = away_goals_ft THEN 1 ELSE 0 END AS points
FROM fact_match WHERE is_finished
UNION ALL
SELECT match_id, league_shortcut, season_start_year, matchday, kickoff_utc,
       away_team_id, FALSE,
       away_goals_ft, home_goals_ft,
       CASE WHEN away_goals_ft > home_goals_ft THEN 3
            WHEN away_goals_ft = home_goals_ft THEN 1 ELSE 0 END
FROM fact_match WHERE is_finished;

CREATE OR REPLACE VIEW final_table AS
SELECT league_shortcut, season_start_year, team_id,
       SUM(points) AS pts, SUM(gf - ga) AS goal_diff, SUM(gf) AS goals,
       RANK() OVER (PARTITION BY league_shortcut, season_start_year
                    ORDER BY SUM(points) DESC, SUM(gf - ga) DESC, SUM(gf) DESC) AS position
FROM fact_team_match
GROUP BY league_shortcut, season_start_year, team_id;

CREATE OR REPLACE VIEW promoted_elo AS
WITH promoted AS (
    SELECT a.team_id, a.season_start_year AS season, a.pts AS bl1_points
    FROM final_table a
    JOIN final_table b ON b.team_id = a.team_id AND b.league_shortcut = 'bl2'
                      AND b.season_start_year = a.season_start_year - 1
    WHERE a.league_shortcut = 'bl1'
), pre AS (
    SELECT DISTINCT ON (p.team_id, p.season)
           p.team_id, p.season, e.rating_after AS elo_before
    FROM promoted p
    JOIN fact_match m ON m.league_shortcut = 'bl2' AND m.season_start_year = p.season - 1
                     AND p.team_id IN (m.home_team_id, m.away_team_id)
    JOIN elo_rating e ON e.match_id = m.match_id AND e.team_id = p.team_id
    ORDER BY p.team_id, p.season, m.kickoff_utc DESC
)
SELECT t.team_name, p.season, ROUND(pre.elo_before) AS elo_before_promotion, p.bl1_points
FROM promoted p
JOIN pre USING (team_id, season)
JOIN dim_team t USING (team_id);
-- END OF FILE