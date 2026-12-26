import plotly.express as px
import streamlit as st
from style import apply_style, style_fig
from db import run_query, season_label
apply_style()
st.title("Title and Relegation Race")

combos = run_query("SELECT DISTINCT league_shortcut, season_start_year "
                   "FROM sim_results ORDER BY 1, 2 DESC")
if combos.empty:
    st.info("No simulations yet. Run: python -m src.model.simulate bl1 2025")
    st.stop()

league = st.selectbox("League", combos["league_shortcut"].unique())
years = combos.loc[combos["league_shortcut"] == league, "season_start_year"]
season = int(st.selectbox("Season", years, format_func=season_label))

labels = {"p_title": "Chance of the title", "p_top4": "Chance of the top 4",
          "p_relegation": "Chance of relegation (bottom 3)"}
metric = st.selectbox("Probability", list(labels), format_func=labels.get)

df = run_query("""
    SELECT s.as_of_matchday AS matchday, t.team_name AS team,
           s.p_title, s.p_top4, s.p_relegation
    FROM sim_results s JOIN dim_team t USING (team_id)
    WHERE s.league_shortcut = :l AND s.season_start_year = :s
    ORDER BY 1""", {"l": league, "s": season})

best = df.groupby("team")[metric].max().sort_values(ascending=False)
chosen = st.multiselect("Teams", sorted(df["team"].unique()), default=list(best.head(5).index))

fig = px.line(df[df["team"].isin(chosen)], x="matchday", y=metric, color="team", markers=True)
fig.update_yaxes(range=[0, 1], tickformat=".0%")
st.plotly_chart(style_fig(fig))
st.caption("Each point comes from 10,000 simulations of the remaining matches "
           "using Elo ratings. Title odds of dominant favourites are probably overstated.")