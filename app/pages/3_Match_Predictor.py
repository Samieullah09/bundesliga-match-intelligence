import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np
import plotly.express as px
import streamlit as st
from scipy.stats import poisson

from db import run_query
from src.model.config import DRAW_SCALE, HOME_BONUS
from src.model.elo import expected_home, outcome_probs
from style import apply_style, scoreboard, style_fig

apply_style()
st.title("🎯 Match Predictor")

# Latest Elo rating of every team
ratings = run_query("""
    SELECT DISTINCT ON (e.team_id) t.team_name, t.icon_url, e.team_id, e.rating_after
    FROM elo_rating e
    JOIN fact_match m USING (match_id)
    JOIN dim_team t USING (team_id)
    ORDER BY e.team_id, m.kickoff_utc DESC""").sort_values("team_name")

names = list(ratings["team_name"])
col1, col2 = st.columns(2)
home = col1.selectbox("Home team", names, index=names.index("FC Bayern München"))
away = col2.selectbox("Away team", names, index=names.index("Borussia Dortmund"))

if home == away:
    st.warning("Pick two different teams.")
    st.stop()

r_home = float(ratings.loc[ratings["team_name"] == home, "rating_after"].iloc[0])
r_away = float(ratings.loc[ratings["team_name"] == away, "rating_after"].iloc[0])

exp_home = expected_home(r_home, r_away, HOME_BONUS)
p_home, p_draw, p_away = outcome_probs(exp_home, DRAW_SCALE)

home_icon = ratings.loc[ratings["team_name"] == home, "icon_url"].iloc[0]
away_icon = ratings.loc[ratings["team_name"] == away, "icon_url"].iloc[0]
scoreboard(home, away, home_icon, away_icon, p_home, p_draw, p_away)
st.caption(f"Elo: {home} {r_home:.0f}, {away} {r_away:.0f} (home bonus {HOME_BONUS} points)")

# Scoreline heatmap from a Poisson goal model (same one as the simulation)
slope, intercept, avg_total = 0.005, 0.015, 2.794  # fitted on 2010-2018, see simulate.py
exp_diff = slope * (r_home + HOME_BONUS - r_away) + intercept
lam_home = max((avg_total + exp_diff) / 2, 0.2)
lam_away = max((avg_total - exp_diff) / 2, 0.2)

goals = np.arange(0, 6)
grid = np.outer(poisson.pmf(goals, lam_home), poisson.pmf(goals, lam_away))

fig = px.imshow(grid, x=[str(g) for g in goals], y=[str(g) for g in goals],
                labels={"x": f"{away} goals", "y": f"{home} goals", "color": "Probability"},
                text_auto=".1%", color_continuous_scale="Greens")
st.subheader("Most likely scorelines")
st.plotly_chart(style_fig(fig))

best = np.unravel_index(grid.argmax(), grid.shape)
st.write(f"Most likely single score: **{best[0]} - {best[1]}** ({grid.max():.1%})")
st.caption("The heatmap uses a Poisson goal model, the win/draw/loss numbers use the Elo model. "
           "They are two models, so the numbers will not match exactly.")