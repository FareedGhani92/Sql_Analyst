"""Streamlit UI. Run: streamlit run streamlit_app.py"""
from pathlib import Path

import pandas as pd
import streamlit as st

from app import config
from app.graph import build_graph

st.set_page_config(page_title="AI Data Analyst", page_icon="📊", layout="wide")



@st.cache_resource(show_spinner="Creating the demo database…")
def ensure_database() -> str:
    """Create the demo database once per server (not once per visitor)."""
    if not Path(config.DB_PATH).exists():
        from app.seed_db import seed

        seed(config.DB_PATH)
    return config.DB_PATH


ensure_database()


@st.cache_resource
def get_graph():
    return build_graph()


EXAMPLES = [
    "What is the total revenue by month in 2026?",
    "Top 10 customers by lifetime spend, with their country",
    "Which product category has the highest return rate?",
    "Average order value by country",
    "Which products were never ordered in the last 90 days?",
]

st.title("📊 AI Data Analyst")
st.caption("Ask questions in plain English → safe read-only SQL → answer, table and chart • LangGraph self-correcting agent")

with st.sidebar:
    st.subheader("Try an example")
    for ex in EXAMPLES:
        if st.button(ex, use_container_width=True):
            st.session_state.q = ex
    st.divider()
    st.caption(f"Database: `{Path(config.DB_PATH).name}` (read-only)")

question = st.text_input("Your question", key="q", placeholder="e.g. Monthly revenue trend for Electronics")

if st.button("Analyze", type="primary") and question.strip():
    with st.spinner("Writing SQL, running it, analysing results…"):
        result = get_graph().invoke({"question": question})

    st.markdown(f"### 💡 Answer\n{result['answer']}")
    if result.get("sql"):
        attempts = result.get("attempts", 1)
        with st.expander(f"🧾 Generated SQL ({attempts} attempt{'s' if attempts > 1 else ''})"):
            st.code(result["sql"], language="sql")

    if result.get("rows"):
        df = pd.DataFrame(result["rows"], columns=result["columns"])
        chart = result.get("chart")
        if chart:
            data = df.set_index(chart["x"])[[chart["y"]]]
            (st.line_chart if chart["type"] == "line" else st.bar_chart)(data)
        st.dataframe(df, use_container_width=True)
        st.caption(f"{result['row_count']} rows")
        st.download_button("⬇️ Download CSV", df.to_csv(index=False), "result.csv")
