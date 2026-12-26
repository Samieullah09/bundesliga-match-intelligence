import plotly.express as px
import streamlit as st
from style import apply_style, style_fig
from db import run_query, season_label
apply_style()
st.title("Home Advantage Lab")

league = st.selectbox("League", ["bl1", "bl2"],
                                            format_func=lambda x: "Bundesliga (1st tier)" if x == "bl1" else "2. Bundesliga (2nd tier)")

df = run_query("""
    SELECT season_start_year AS year,
           ROUND(100.0 * AVG((home_goals_ft > away_goals_ft)::int), 1) AS home_win_pct,
           ROUND(100.0 * AVG((home_goals_ft = away_goals_ft)::int), 1) AS draw_pct,
           ROUND(100.0 * AVG((home_goals_ft < away_goals_ft)::int), 1) AS away_win_pct,
           ROUND(AVG(home_goals_ft + away_goals_ft), 2) AS goals_per_match
    FROM fact_match WHERE is_finished AND league_shortcut = :l
    GROUP BY 1 ORDER BY 1""", {"l": league})
df["season"] = df["year"].map(season_label)
df["period"] = df["year"].map(lambda y: "2020/21 (mostly without fans)" if y == 2020 else "Other seasons")

fig = px.bar(df, x="season", y="home_win_pct", color="period",
             color_discrete_map={"2020/21 (mostly without fans)": "crimson",
                                 "Other seasons": "steelblue"})
st.plotly_chart(style_fig(fig))

covid = float(df.loc[df["year"] == 2020, "home_win_pct"].iloc[0])
others = float(df.loc[df["year"] != 2020, "home_win_pct"].mean())
left, right = st.columns(2)
left.metric("Home win % in 2020/21", f"{covid:.1f}%")
right.metric("Average of all other seasons", f"{others:.1f}%", delta=f"{covid - others:+.1f} pts")

st.dataframe(df[["season", "home_win_pct", "draw_pct", "away_win_pct", "goals_per_match"]],
             hide_index=True)
st.caption("The whole season is compared because the attendance column is often missing in the data.")