import plotly.express as px
import streamlit as st

from db import run_query, season_label
from style import apply_style, style_fig

apply_style()
st.title("🕒 Time Machine Table")

league = st.selectbox("League", ["bl1", "bl2"],
                      format_func=lambda x: "1. Bundesliga" if x == "bl1" else "2. Bundesliga")
seasons = run_query("SELECT DISTINCT season_start_year FROM fact_match "
                    "WHERE league_shortcut = :l ORDER BY 1 DESC", {"l": league})
season = st.selectbox("Season", seasons["season_start_year"], format_func=season_label)
matchday = st.slider("As of matchday", 1, 34, 34)

table = run_query("""
    SELECT RANK() OVER (ORDER BY SUM(f.points) DESC, SUM(f.gf - f.ga) DESC, SUM(f.gf) DESC) AS pos,
           t.icon_url AS crest, t.team_name AS team, COUNT(*) AS played,
           SUM((f.points = 3)::int) AS won, SUM((f.points = 1)::int) AS drawn,
           SUM((f.points = 0)::int) AS lost,
           SUM(f.gf) AS gf, SUM(f.ga) AS ga, SUM(f.gf - f.ga) AS gd, SUM(f.points) AS points
    FROM fact_team_match f JOIN dim_team t USING (team_id)
    WHERE f.league_shortcut = :league AND f.season_start_year = :season AND f.matchday <= :md
    GROUP BY t.team_id, t.team_name, t.icon_url
    ORDER BY pos
""", {"league": league, "season": int(season), "md": matchday})

st.subheader(f"{season_label(season)}, after matchday {matchday}")


def colour_rows(row):
    """Green for Champions League places, red for relegation (1. Bundesliga only)."""
    if league == "bl1" and row["pos"] <= 4:
        return ["background-color: rgba(0,229,160,0.16)"] * len(row)
    if league == "bl1" and row["pos"] >= len(table) - 2:
        return ["background-color: rgba(251,113,133,0.18)"] * len(row)
    return [""] * len(row)


st.dataframe(table.style.apply(colour_rows, axis=1), hide_index=True,
             column_config={"crest": st.column_config.ImageColumn("", width="small")})

fig = px.bar(table.sort_values("points"), x="points", y="team", orientation="h",
             color="points", color_continuous_scale="Tealgrn", text="points")
st.plotly_chart(style_fig(fig))