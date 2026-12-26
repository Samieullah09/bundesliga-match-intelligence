import plotly.express as px
import streamlit as st

from db import run_query, season_label
from style import apply_style, crest, form_pills, style_fig

apply_style()
st.title("👤 Team Profile")

teams = run_query("SELECT team_id, team_name, icon_url FROM dim_team WHERE team_id IN "
                  "(SELECT home_team_id FROM fact_match) ORDER BY team_name")
names = dict(zip(teams["team_id"], teams["team_name"]))
default = int(teams.index[teams["team_name"].str.contains("Bayern")][0])
team_id = int(st.selectbox("Team", teams["team_id"], index=default, format_func=names.get))
params = {"t": team_id}

icon = teams.loc[teams["team_id"] == team_id, "icon_url"].iloc[0]
st.markdown(f'<div style="display:flex;align-items:center;gap:18px">{crest(icon, 80)}'
            f'<h2 style="margin:0">{names[team_id]}</h2></div>', unsafe_allow_html=True)

# Elo curve over all seasons
elo = run_query("""
    SELECT m.kickoff_utc::date AS date, e.rating_after AS elo
    FROM elo_rating e JOIN fact_match m USING (match_id)
    WHERE e.team_id = :t ORDER BY m.kickoff_utc""", params)
st.subheader("Elo rating over time")
st.plotly_chart(style_fig(px.line(elo, x="date", y="elo")))

# Home vs away points per match, per season
split = run_query("""
    SELECT season_start_year AS year,
           CASE WHEN is_home THEN 'Home' ELSE 'Away' END AS venue,
           ROUND(AVG(points), 2) AS points_per_match
    FROM fact_team_match WHERE team_id = :t GROUP BY 1, 2 ORDER BY 1""", params)
split["season"] = split["year"].map(season_label)
st.subheader("Points per match: home vs away")
st.plotly_chart(style_fig(px.bar(split, x="season", y="points_per_match",
                                 color="venue", barmode="group")))

# Last 10 results
last10 = run_query("""
    WITH x AS (
        SELECT kickoff_utc, home_team_id, away_team_id,
               home_goals_ft AS hg, away_goals_ft AS ag
        FROM fact_match
        WHERE is_finished AND :t IN (home_team_id, away_team_id)
        ORDER BY kickoff_utc DESC LIMIT 10)
    SELECT x.kickoff_utc::date AS date,
           CASE WHEN x.home_team_id = :t THEN 'Home' ELSE 'Away' END AS venue,
           o.team_name AS opponent,
           x.hg::text || ' - ' || x.ag::text AS score,
           CASE SIGN((x.hg - x.ag) * CASE WHEN x.home_team_id = :t THEN 1 ELSE -1 END)
                WHEN 1 THEN 'W' WHEN 0 THEN 'D' ELSE 'L' END AS result
    FROM x JOIN dim_team o
      ON o.team_id = CASE WHEN x.home_team_id = :t THEN x.away_team_id ELSE x.home_team_id END
    ORDER BY x.kickoff_utc DESC""", params)
st.subheader("Last 10 results")
st.markdown(form_pills(list(last10["result"])[::-1]), unsafe_allow_html=True)
st.dataframe(last10, hide_index=True)