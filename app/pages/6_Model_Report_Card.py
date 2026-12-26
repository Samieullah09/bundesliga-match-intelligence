import plotly.graph_objects as go
import streamlit as st
from style import apply_style, style_fig
from db import run_query
apply_style()
st.title("Model Report Card")
st.write("Elo model fitted on 2010-2018, tested on 2019-2025 (1. and 2. Bundesliga).")

scores = run_query("SELECT * FROM model_scores")
cal = run_query("SELECT * FROM model_calibration")

model = float(scores.loc[scores["model"] == "Elo model", "brier"].iloc[0])
naive = float(scores.loc[scores["model"] == "Naive baseline", "brier"].iloc[0])

a, b, c = st.columns(3)
a.metric("Elo model Brier score", f"{model:.4f}")
b.metric("Naive baseline Brier score", f"{naive:.4f}")
c.metric("Improvement", f"{(naive - model) / naive:.1%}")
st.caption("Brier score: lower is better.")

st.subheader("Calibration: predicted vs actual frequency")
fig = go.Figure()
fig.add_scatter(x=[0, 1], y=[0, 1], mode="lines", name="Perfect", line=dict(dash="dash"))
fig.add_scatter(x=cal["predicted"], y=cal["actual"], mode="lines+markers",
                name="Elo model", text=cal["n"].astype(str) + " predictions")
fig.update_xaxes(title="Predicted probability", range=[0, 1])
fig.update_yaxes(title="Actual frequency", range=[0, 1])
st.plotly_chart(style_fig(fig))
st.dataframe(cal, hide_index=True)

st.subheader("Where the model works and where it does not")
st.markdown("""
- **Works:** beats the naive baseline, and is well calibrated for balanced matches (30% to 40%).
- **Overconfident:** for strong favourites (above 60%) the actual win rate is lower than predicted.
- **Weak:** Elo before promotion has almost no link (correlation 0.03) with a promoted team's first Bundesliga points.
- **Season odds:** in the 2025/26 backtest it found the champion, but gave Hoffenheim and Leverkusen more top-4 chance than Leipzig and Stuttgart.
""")