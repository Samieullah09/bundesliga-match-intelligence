-- Helper view: one row per team per match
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

-- Q1: Final table of every season and its champion
CREATE OR REPLACE VIEW final_table AS
SELECT league_shortcut, season_start_year, team_id,
       SUM(points) AS pts, SUM(gf - ga) AS goal_diff, SUM(gf) AS goals,
       RANK() OVER (PARTITION BY league_shortcut, season_start_year
                    ORDER BY SUM(points) DESC, SUM(gf - ga) DESC, SUM(gf) DESC) AS position
FROM fact_team_match
GROUP BY league_shortcut, season_start_year, team_id;

SELECT f.league_shortcut, f.season_start_year, t.team_name, f.pts, f.goal_diff
FROM final_table f JOIN dim_team t USING (team_id)
WHERE f.position = 1
ORDER BY 1, 2;

-- Q2: Home win, draw and away win % per season (lowest home win first)
SELECT league_shortcut, season_start_year,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct,
       ROUND(100.0 * AVG((home_goals_ft = away_goals_ft)::int), 1) AS draw_pct,
       ROUND(100.0 * AVG((home_goals_ft < away_goals_ft)::int), 1) AS away_win_pct
FROM fact_match WHERE is_finished
GROUP BY 1, 2
ORDER BY home_win_pct;

-- Q3: Home advantage around the empty stadium season (2020/21)
SELECT league_shortcut, season_start_year,
       COUNT(*) FILTER (WHERE COALESCE(attendance, 0) = 0) AS zero_or_null_crowd,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct,
       ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int)
             FILTER (WHERE COALESCE(attendance, 0) = 0), 1) AS home_win_pct_no_crowd
FROM fact_match
WHERE is_finished AND season_start_year BETWEEN 2018 AND 2022
GROUP BY 1, 2
ORDER BY 1, 2;

-- Q4a: Goals per match per season
SELECT league_shortcut, season_start_year,
       ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match
FROM fact_match WHERE is_finished
GROUP BY 1, 2
ORDER BY 1, 2;

-- Q4b: Goals by 15 minute bucket
SELECT CASE WHEN minute IS NULL THEN 'unknown'
            WHEN minute <= 15 THEN '01-15' WHEN minute <= 30 THEN '16-30'
            WHEN minute <= 45 THEN '31-45' WHEN minute <= 60 THEN '46-60'
            WHEN minute <= 75 THEN '61-75' WHEN minute <= 90 THEN '76-90'
            ELSE '90+' END AS bucket,
       COUNT(*) AS goals
FROM fact_goal
GROUP BY 1
ORDER BY 1;

-- Q5a: Matches where the team behind at halftime won
SELECT match_id, season_start_year, home_goals_ht, away_goals_ht, home_goals_ft, away_goals_ft
FROM fact_match
WHERE (home_goals_ht < away_goals_ht AND home_goals_ft > away_goals_ft)
   OR (home_goals_ht > away_goals_ht AND home_goals_ft < away_goals_ft)
ORDER BY kickoff_utc;

-- Q5b: Chance of winning when leading at halftime
SELECT ROUND(100.0 * AVG((
           (home_goals_ht > away_goals_ht AND home_goals_ft > away_goals_ft) OR
           (home_goals_ht < away_goals_ht AND home_goals_ft < away_goals_ft))::int), 1) AS win_pct
FROM fact_match
WHERE is_finished AND home_goals_ht <> away_goals_ht;

-- Q6: Biggest comebacks (won after trailing by 2 or more)
WITH comeback AS (
    SELECT m.match_id,
           CASE WHEN m.home_goals_ft > m.away_goals_ft
                THEN MAX(g.score_away_after - g.score_home_after)
                ELSE MAX(g.score_home_after - g.score_away_after) END AS deficit
    FROM fact_match m JOIN fact_goal g USING (match_id)
    WHERE m.home_goals_ft <> m.away_goals_ft
    GROUP BY m.match_id
)
SELECT m.season_start_year, h.team_name AS home, a.team_name AS away,
       m.home_goals_ft, m.away_goals_ft, c.deficit
FROM comeback c
JOIN fact_match m USING (match_id)
JOIN dim_team h ON h.team_id = m.home_team_id
JOIN dim_team a ON a.team_id = m.away_team_id
WHERE c.deficit >= 2
ORDER BY c.deficit DESC, m.kickoff_utc;

-- Q7: Late goals (after minute 85) that changed who was leading
WITH g AS (
    SELECT goal_id, match_id, minute,
           score_home_after AS h, score_away_after AS a,
           LAG(score_home_after, 1, 0) OVER w AS prev_h,
           LAG(score_away_after, 1, 0) OVER w AS prev_a
    FROM fact_goal
    WINDOW w AS (PARTITION BY match_id ORDER BY score_home_after + score_away_after, goal_id)
)
SELECT m.season_start_year, m.matchday, ht.team_name AS home, at.team_name AS away,
       g.minute, g.prev_h || '-' || g.prev_a AS before, g.h || '-' || g.a AS after
FROM g
JOIN fact_match m USING (match_id)
JOIN dim_team ht ON ht.team_id = m.home_team_id
JOIN dim_team at ON at.team_id = m.away_team_id
WHERE g.minute > 85 AND SIGN(g.h - g.a) <> SIGN(g.prev_h - g.prev_a)
ORDER BY m.kickoff_utc DESC;

-- Q8a: Top 10 scorers per season (own goals excluded)
WITH s AS (
    SELECT m.league_shortcut, m.season_start_year, g.scorer_id,
           MAX(g.scorer_name) AS player, COUNT(*) AS goals,
           COUNT(*) FILTER (WHERE g.is_penalty) AS penalties
    FROM fact_goal g JOIN fact_match m USING (match_id)
    WHERE NOT g.is_own_goal AND g.scorer_id IS NOT NULL
    GROUP BY 1, 2, 3
), r AS (
    SELECT *, ROW_NUMBER() OVER (PARTITION BY league_shortcut, season_start_year
                                 ORDER BY goals DESC, player) AS rn
    FROM s
)
SELECT league_shortcut, season_start_year, rn, player, goals, penalties
FROM r WHERE rn <= 10
ORDER BY 1, 2, rn;

-- Q8b: Penalty share of all goals per season
SELECT m.league_shortcut, m.season_start_year,
       ROUND(100.0 * AVG(g.is_penalty::int), 1) AS penalty_pct
FROM fact_goal g JOIN fact_match m USING (match_id)
GROUP BY 1, 2
ORDER BY 1, 2;

-- Q9a: Average attendance per stadium
SELECT v.stadium, v.city, ROUND(AVG(m.attendance)) AS avg_attendance, COUNT(*) AS matches
FROM fact_match m JOIN dim_venue v USING (venue_id)
WHERE m.attendance > 0
GROUP BY 1, 2
ORDER BY avg_attendance DESC;

-- Q9b: Correlation between attendance and home team points
SELECT ROUND(CORR(m.attendance::float, t.points::float)::numeric, 3) AS correlation
FROM fact_match m
JOIN fact_team_match t ON t.match_id = m.match_id AND t.is_home
WHERE m.attendance > 0;

-- Q10: Matchdays with the most goals in history
SELECT league_shortcut, season_start_year, matchday,
       SUM(home_goals_ft + away_goals_ft) AS total_goals
FROM fact_match WHERE is_finished
GROUP BY 1, 2, 3
ORDER BY total_goals DESC
LIMIT 5;

-- Q11: Points mismatches against the API table (teams per season)
SELECT league_shortcut, season_start_year, COUNT(*) AS teams_off
FROM table_validation WHERE points_diff <> 0
GROUP BY 1, 2
ORDER BY 1, 2;

-- Q12: Goal rows vs final score, per season (last row = overall)
WITH c AS (
    SELECT m.match_id, m.season_start_year,
           m.home_goals_ft + m.away_goals_ft AS ft_goals,
           COUNT(g.goal_id) AS goal_rows
    FROM fact_match m LEFT JOIN fact_goal g USING (match_id)
    WHERE m.is_finished
    GROUP BY 1, 2, 3
)
SELECT season_start_year, COUNT(*) AS matches,
       COUNT(*) FILTER (WHERE ft_goals <> goal_rows) AS mismatched,
       ROUND(100.0 * AVG((ft_goals <> goal_rows)::int), 1) AS mismatch_pct
FROM c
GROUP BY ROLLUP (season_start_year)
ORDER BY 1;

-- Q13: Longest unbeaten streaks (gaps and islands)
WITH r AS (
    SELECT team_id, kickoff_utc, points,
           ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY kickoff_utc) AS rn
    FROM fact_team_match
), u AS (
    SELECT *, rn - ROW_NUMBER() OVER (PARTITION BY team_id ORDER BY kickoff_utc) AS grp
    FROM r WHERE points > 0   -- win or draw
)
SELECT t.team_name, COUNT(*) AS streak,
       MIN(kickoff_utc)::date AS start_date, MAX(kickoff_utc)::date AS end_date
FROM u JOIN dim_team t USING (team_id)
GROUP BY t.team_name, u.team_id, u.grp
ORDER BY streak DESC
LIMIT 10;

-- Q14: Rolling form, points in the last 5 matches (one team shown)
SELECT team_id, kickoff_utc, points,
       SUM(points) OVER (PARTITION BY team_id ORDER BY kickoff_utc
                         ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS form_last_5
FROM fact_team_match
WHERE team_id = (SELECT team_id FROM dim_team WHERE team_name ILIKE '%Bayern%' LIMIT 1)
ORDER BY kickoff_utc;

-- Q15: Promoted teams, Elo before promotion vs points in first bl1 season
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

-- Q16: Highest Elo rating ever reached (best moment of each team), with date
SELECT * FROM (
    SELECT DISTINCT ON (e.team_id)
           t.team_name, e.rating_after, m.kickoff_utc::date AS reached_on
    FROM elo_rating e
    JOIN fact_match m USING (match_id)
    JOIN dim_team t USING (team_id)
    ORDER BY e.team_id, e.rating_after DESC
) x
ORDER BY rating_after DESC
LIMIT 10;

-- Q17: Share of test-season matches won by the Elo favourite (home bonus = 60)
WITH x AS (
    SELECT m.home_goals_ft AS hg, m.away_goals_ft AS ag,
           h.rating_before AS rh, a.rating_before AS ra
    FROM fact_match m
    JOIN elo_rating h ON h.match_id = m.match_id AND h.team_id = m.home_team_id
    JOIN elo_rating a ON a.match_id = m.match_id AND a.team_id = m.away_team_id
    WHERE m.is_finished AND m.season_start_year >= 2019
)
SELECT ROUND(100.0 * AVG(((rh + 60 > ra AND hg > ag) OR (rh + 60 < ra AND hg < ag))::int), 1) AS favourite_won_pct,
       ROUND(100.0 * AVG((hg = ag)::int), 1) AS draw_pct
FROM x;

-- Q18: EXPLAIN ANALYZE on Q14 (rolling form), before and after indexes
-- Indexes are defined in 02_indexes.sql
-- Before indexes: Execution Time = 2.126 ms
-- After indexes:  Execution Time = 0.550 ms
EXPLAIN ANALYZE
SELECT team_id, kickoff_utc, points,
       SUM(points) OVER (PARTITION BY team_id ORDER BY kickoff_utc
                         ROWS BETWEEN 4 PRECEDING AND CURRENT ROW) AS form_last_5
FROM fact_team_match
WHERE team_id = (SELECT team_id FROM dim_team WHERE team_name ILIKE '%Bayern%' LIMIT 1)
ORDER BY kickoff_utc;