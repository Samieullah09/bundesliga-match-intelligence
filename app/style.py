from pathlib import Path

import streamlit as st

from widgets import crest, hero, scoreboard, form_pills  # noqa: F401

COLORS = ["#00E5A0", "#38BDF8", "#A78BFA", "#F472B6", "#FBBF24", "#FB7185", "#34D399", "#60A5FA"]
CSS_FILE = Path(__file__).with_name("style.css")

# (file, label) of every page in the top bar
PAGES = [
    ("main.py", "Home"),
    ("pages/1_Time_Machine.py", "Time Machine"),
    ("pages/2_Team_Profile.py", "Team Profile"),
    ("pages/3_Match_Predictor.py", "Match Predictor"),
    ("pages/4_Title_Race.py", "Title Race"),
    ("pages/5_Home_Advantage.py", "Home Advantage"),
    ("pages/6_Model_Report_Card.py", "Model Report Card"),
    ("pages/7_Data_Health.py", "Data Health"),
]


def top_nav():
    """Glass navigation bar at the top of every page."""
    with st.container(key="topbar"):
        widths = [30] + [len(label) + 5 for _, label in PAGES]
        cols = st.columns(widths)
        cols[0].markdown('<div class="brand">⚽ BUNDESLIGA <span>AI</span></div>',
                         unsafe_allow_html=True)
        for col, (path, label) in zip(cols[1:], PAGES):
            col.page_link(path, label=label)


def apply_style():
    """Page setup, stadium look and top bar. Call first in every page."""
    st.set_page_config(page_title="Bundesliga Match Intelligence", page_icon="⚽",
                       layout="wide", initial_sidebar_state="collapsed")
    css = CSS_FILE.read_text(encoding="utf-8")
    st.markdown("<style>" + css + "</style>", unsafe_allow_html=True)
    top_nav()


def style_fig(fig):
    """Transparent dark Plotly chart with neon colours."""
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                      plot_bgcolor="rgba(0,0,0,0)", colorway=COLORS,
                      font=dict(family="Poppins", color="#E8ECF8"),
                      margin=dict(l=10, r=10, t=40, b=10), legend=dict(bgcolor="rgba(0,0,0,0)"))
    return fig
# END OF FILE