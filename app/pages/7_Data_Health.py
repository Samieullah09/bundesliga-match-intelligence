import streamlit as st
from style import apply_style, style_fig
from db import run_query
apply_style()
st.title("Data Health")

st.subheader("Pipeline run log (latest 20 steps)")
st.dataframe(run_query("""
    SELECT run_id, pipeline_step, status, started_at, finished_at, error_message
    FROM etl_run_log ORDER BY run_id DESC LIMIT 20"""), hide_index=True)

st.subheader("Data-quality rules (latest result of each rule)")
st.dataframe(run_query("""
    SELECT * FROM (
        SELECT DISTINCT ON (rule_name) rule_name, table_name, severity, passed, failed_rows, checked_at
        FROM dq_results ORDER BY rule_name, check_id DESC) x
    ORDER BY passed, severity, rule_name"""), hide_index=True)

st.subheader("Official table vs table computed from matches: exceptions")
st.dataframe(run_query("""
    SELECT v.league_shortcut, v.season_start_year, t.team_name,
           v.official_points, v.computed_points, v.points_diff
    FROM table_validation v JOIN dim_team t USING (team_id)
    WHERE v.points_diff <> 0
    ORDER BY 1, 2, v.computed_points DESC"""), hide_index=True)
st.caption("The API's official table for 2. Bundesliga 2010/11 is empty (0 matches), "
           "so all 18 teams of that season differ.")