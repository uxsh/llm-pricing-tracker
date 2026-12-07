"""Interactive Streamlit view of model pricing and simulated workload economics."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from dashboard.queries import query_view

ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "data" / "warehouse.duckdb"


def _simulate(
    models: pd.DataFrame,
    monthly_requests: int,
    input_tokens: int,
    output_tokens: int,
    cache_hit_rate: float,
    reasoning_share: float,
) -> pd.DataFrame:
    rows = models.copy()
    cache_price = rows["cache_read_usd_per_1m"].fillna(rows["input_usd_per_1m"])
    input_rate = rows["input_usd_per_1m"] * (1 - cache_hit_rate) + cache_price * cache_hit_rate
    reasoning_rate = rows["reasoning_usd_per_1m"].fillna(rows["output_usd_per_1m"])
    output_rate = (
        rows["output_usd_per_1m"] * (1 - reasoning_share) + reasoning_rate * reasoning_share
    )
    rows["estimated_monthly_cost_usd"] = (
        monthly_requests * (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000
    )
    return rows.sort_values("estimated_monthly_cost_usd").dropna(
        subset=["estimated_monthly_cost_usd"]
    )


def main() -> None:
    st.set_page_config(page_title="LLM Pricing Tracker", layout="wide")
    st.title("AI & LLM API Pricing & Model Economics")
    if not DATABASE.exists():
        st.error("Warehouse not found. Run `llm-pricing-etl` to fetch and load pricing data.")
        st.stop()
    models = query_view("vw_current_model_economics", DATABASE)
    providers = query_view("vw_provider_summary", DATABASE)
    changes = query_view("vw_price_change_changelog", DATABASE)
    if models.empty:
        st.warning("No current models are available in the warehouse.")
        st.stop()

    today = datetime.now(UTC).date()
    cutoff = today - timedelta(days=30)
    changes["change_date"] = pd.to_datetime(changes["change_date"]).dt.date
    recent = changes[(changes["change_date"] >= cutoff) & (changes["change_date"] <= today)]
    deltas = recent[
        (recent["event_type"] == "repriced") & (recent["prior_blended_cost"] > 0)
    ].copy()
    deltas["delta_pct"] = (
        (deltas["new_blended_cost"] - deltas["prior_blended_cost"])
        / deltas["prior_blended_cost"]
        * 100
    )
    mean_delta = deltas["delta_pct"].mean()

    paid_models = models[~models["is_free_tier"] & ~models["is_meta_router"]]
    median_efficiency = paid_models["context_cost_efficiency"].median()
    kpis = st.columns(5)
    kpis[0].metric("Current models", f"{len(models):,}")
    kpis[1].metric("Providers", f"{models['provider'].nunique():,}")
    kpis[2].metric(
        "30-day mean price delta", f"{mean_delta:+.1f}%" if pd.notna(mean_delta) else "N/A"
    )
    kpis[3].metric(
        "Median context tokens / USD",
        f"{median_efficiency:,.0f}" if pd.notna(median_efficiency) else "N/A",
    )
    paid_median = providers["paid_median_blended_cost"].median()
    kpis[4].metric(
        "Median paid blended cost / 1M", f"${paid_median:.4f}" if pd.notna(paid_median) else "N/A"
    )

    st.subheader("Provider economics")
    st.bar_chart(providers.set_index("provider")["paid_median_blended_cost"])
    st.subheader("Workload cost simulator")
    with st.sidebar:
        st.header("Workload assumptions")
        monthly_requests = st.number_input(
            "Monthly requests", min_value=1, value=100_000, step=10_000
        )
        input_tokens = st.number_input(
            "Average input tokens / request", min_value=0, value=2_000, step=100
        )
        output_tokens = st.number_input(
            "Average output tokens / request", min_value=0, value=500, step=100
        )
        cache_hit_rate = st.slider("Prompt-cache hit rate", 0.0, 1.0, 0.0, 0.05)
        reasoning_share = st.slider("Reasoning share of output tokens", 0.0, 1.0, 0.0, 0.05)
        include_free = st.checkbox("Include free tiers", value=False)
        include_meta = st.checkbox("Include meta-routers", value=False)
    candidates = models.copy()
    if not include_free:
        candidates = candidates[~candidates["is_free_tier"]]
    if not include_meta:
        candidates = candidates[~candidates["is_meta_router"]]
    ranked = _simulate(
        candidates, monthly_requests, input_tokens, output_tokens, cache_hit_rate, reasoning_share
    )
    st.dataframe(
        ranked[
            [
                "provider",
                "model_name",
                "estimated_monthly_cost_usd",
                "context_length",
                "max_input_tokens",
                "max_output_tokens",
                "blended_cost_usd_per_1m",
                "context_cost_efficiency",
                "is_free_tier",
            ]
        ].head(30),
        use_container_width=True,
        hide_index=True,
    )
    st.subheader("Pricing and catalog changelog (30 days)")
    st.dataframe(
        recent.sort_values("change_date", ascending=False),
        use_container_width=True,
        hide_index=True,
    )


if __name__ == "__main__":
    main()
