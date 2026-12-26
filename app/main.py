import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pandas as pd
import streamlit as st

from db import run_query
from src.model.config import DRAW_SCALE, HOME_BONUS
from src.model.elo import expected_home, outcome_probs
from style import apply_style
from widgets import (bar_row, hero, list_row, match_card, panel, scoreboard,
                     scorer_card, table_rows, tiles)

apply_style()

season = int(run_query("SELECT MAX(season_start_year) AS s FROM fact_match "
                       "WHERE league_shortcut = 'bl1'")["s"].iloc[0])
label = f"{season}/{str(season + 1)[-2:]}"
params = {"s": season}

overview = run_query("""
    SELECT COUNT(*) AS matches, SUM(home_goals_ft + away_goals_ft) AS goals,
           ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS gpm,
           ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win
    FROM fact_match WHERE is_finished""").iloc[0]

scorer = run_query("""
    SELECT MAX(g.scorer_name) AS player, COUNT(*) AS goals,
           COUNT(*) FILTER (WHERE g.is_penalty) AS pens
    FROM fact_goal g JOIN fact_match m USING (match_id)
    WHERE m.league_shortcut = 'bl1' AND m.season_start_year = :s
      AND NOT g.is_own_goal AND g.scorer_id IS NOT NULL
    GROUP BY g.scorer_id ORDER BY goals DESC LIMIT 1""", params)

last = run_query("""
    SELECT m.matchday, m.kickoff_utc::date AS day, v.stadium,
           h.team_name AS home, h.icon_url AS home_icon,
           a.team_name AS away, a.icon_url AS away_icon, m.home_goals_ft, m.away_goals_ft
    FROM fact_match m
    JOIN dim_team h ON h.team_id = m.home_team_id
    JOIN dim_team a ON a.team_id = m.away_team_id
    LEFT JOIN dim_venue v ON v.venue_id = m.venue_id
    WHERE m.league_shortcut = 'bl1' AND m.is_finished
    ORDER BY m.kickoff_utc DESC LIMIT 1""")

table = run_query("""
    SELECT f.position, t.icon_url, t.team_name, f.goal_diff, f.pts
    FROM final_table f JOIN dim_team t USING (team_id)
    WHERE f.league_shortcut = 'bl1' AND f.season_start_year = :s
    ORDER BY f.position LIMIT 6""", params)

# Simulation as of matchday 24 (or the latest one available before it)
md = run_query("SELECT MAX(as_of_matchday) AS md FROM sim_results WHERE league_shortcut = 'bl1' "
               "AND season_start_year = :s AND as_of_matchday <= 24", params)["md"].iloc[0]
sim = None
if pd.notna(md):
    sim = run_query("""
        SELECT t.team_name, t.icon_url, s.expected_points, s.p_title, s.p_top4, s.p_relegation
        FROM sim_results s JOIN dim_team t USING (team_id)
        WHERE s.league_shortcut = 'bl1' AND s.season_start_year = :s AND s.as_of_matchday = :md""",
                    {"s": season, "md": int(md)})
    for col in ["expected_points", "p_title", "p_top4", "p_relegation"]:
        sim[col] = sim[col].astype(float)

elo = run_query("""
    SELECT t.team_name, t.icon_url, x.rating_after
    FROM dim_team t
    JOIN LATERAL (SELECT e.rating_after FROM elo_rating e JOIN fact_match m USING (match_id)
                  WHERE e.team_id = t.team_id ORDER BY m.kickoff_utc DESC LIMIT 1) x ON TRUE
    WHERE t.team_name IN ('FC Bayern München', 'Borussia Dortmund')""")
rated = {r.team_name: r for r in elo.itertuples()}

left, centre, right = st.columns([1.1, 1.6, 1.1], gap="medium")

with left:
    panel("AI Powered Dashboard", tiles([
        ("🏟️", "Matches", f"{int(overview['matches']):,}", "16 seasons"),
        ("⚽", "Goals", f"{int(overview['goals']):,}", f"{float(overview['gpm']):.2f} per match"),
        ("🏠", "Home wins", f"{float(overview['home_win']):.1f}%", "of all matches"),
        ("🎲", "Simulations", "10,000", "per matchday"),
    ]), "Analysis of 1. and 2. Bundesliga")
    if not scorer.empty:
        s = scorer.iloc[0]
        panel(f"Top Scorer {label}", scorer_card(s["player"], int(s["goals"]),
                                                  f"{int(s['pens'])} penalties · 1. Bundesliga"))
    if sim is not None:
        rows = "".join(bar_row(r.icon_url, r.team_name, r.p_relegation, "#FB7185")
                       for r in sim.sort_values("p_relegation", ascending=False).head(5).itertuples())
        panel("AI Prediction", rows, f"Relegation probability, as of matchday {int(md)}")

with centre:
    hero("BUNDESLIGA<br>MATCH INTELLIGENCE",
         "Elo ratings, Monte Carlo season simulations and the truth about home advantage.",
         ["16 seasons", "Elo model", "Poisson goals", "10,000 simulations"])

    st.markdown('<div class="section">AI Match Predictor</div>', unsafe_allow_html=True)
    home_name, away_name = "FC Bayern München", "Borussia Dortmund"
    if home_name in rated and away_name in rated:
        h, a = rated[home_name], rated[away_name]
        exp_home = expected_home(float(h.rating_after), float(a.rating_after), HOME_BONUS)
        p_home, p_draw, p_away = outcome_probs(exp_home, DRAW_SCALE)
        scoreboard(home_name, away_name, h.icon_url, a.icon_url, p_home, p_draw, p_away)
    st.caption("Pick any two teams on the Match Predictor page.")

    if sim is not None:
        rows = "".join(list_row(r.icon_url, r.team_name, f"{r.expected_points:.0f} pts  |  {r.p_title:.0%} title")
                       for r in sim.sort_values("expected_points", ascending=False).head(5).itertuples())
        panel("Simulated Standing", rows, f"Expected final points, as of matchday {int(md)}")

with right:
    if not last.empty:
        m = last.iloc[0]
        note = f"Matchday {int(m['matchday'])} · {m['day']} · {m['stadium'] or ''}"
        panel("Latest Result", match_card(m["home"], m["away"], m["home_icon"], m["away_icon"],
                                          int(m["home_goals_ft"]), int(m["away_goals_ft"]), note),
              "1. Bundesliga")
    rows = [(r.position, r.icon_url, r.team_name, r.goal_diff, r.pts) for r in table.itertuples()]
    panel("League Table", table_rows(rows), f"Season {label}, top 6")
    if sim is not None:
        rows = "".join(bar_row(r.icon_url, r.team_name, r.p_top4, "#00E5A0")
                       for r in sim.sort_values("p_top4", ascending=False).head(5).itertuples())
        panel("Top 4 Race", rows, f"Champions League chance, as of matchday {int(md)}")
# END OF FILE

import plotly.express as px
from style import style_fig

st.markdown('<div class="section">Elo rating over time (hover over the lines)</div>',
            unsafe_allow_html=True)
elo_line = run_query("""
    SELECT m.kickoff_utc::date AS date, t.team_name AS team, e.rating_after AS elo
    FROM elo_rating e
    JOIN fact_match m USING (match_id)
    JOIN dim_team t USING (team_id)
    WHERE t.team_name IN ('FC Bayern München', 'Borussia Dortmund', 'Bayer 04 Leverkusen', 'RB Leipzig')
    ORDER BY m.kickoff_utc""")
elo_line["elo"] = elo_line["elo"].astype(float)
fig = px.line(elo_line, x="date", y="elo", color="team")
fig.update_traces(hovertemplate="%{y:.0f} Elo<br>%{x}")
st.plotly_chart(style_fig(fig))

st.markdown('<div class="section">Explore more</div>', unsafe_allow_html=True)
links = st.columns(4)
links[0].page_link("pages/1_Time_Machine.py", label="Time Machine", icon="🕒")
links[1].page_link("pages/3_Match_Predictor.py", label="Match Predictor", icon="🎯")
links[2].page_link("pages/4_Title_Race.py", label="Title Race", icon="🏆")
links[3].page_link("pages/6_Model_Report_Card.py", label="Model Report Card", icon="📊")