"""Cached read-only access to the warehouse's published analytical views."""

from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

ALLOWED_VIEWS = {
    "vw_current_model_economics",
    "vw_price_change_changelog",
    "vw_provider_summary",
}


@st.cache_data(ttl=300, show_spinner=False)
def _read_view(view_name: str, database_path: str, warehouse_version: int) -> pd.DataFrame:
    del warehouse_version
    with duckdb.connect(database_path, read_only=True) as connection:
        return connection.execute(f"SELECT * FROM {view_name}").fetchdf()


def query_view(view_name: str, database_path: Path) -> pd.DataFrame:
    """Query an allowlisted analytical view and refresh cache after warehouse writes."""
    if view_name not in ALLOWED_VIEWS:
        raise ValueError(f"Dashboard may query analytical views only: {view_name}")
    version = database_path.stat().st_mtime_ns
    return _read_view(view_name, str(database_path), version)
