import os

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()


@st.cache_resource
def get_engine():
    """One database connection pool for the whole app."""
    return create_engine(os.getenv("DATABASE_URL"))


@st.cache_data(ttl=600)
def run_query(sql, params=None):
    """Run a SELECT and return a DataFrame; results are cached for 10 minutes."""
    with get_engine().connect() as conn:
        return pd.read_sql(text(sql), conn, params=params)


def season_label(year):
    """2024 -> '2024/25'."""
    return f"{year}/{str(year + 1)[-2:]}"