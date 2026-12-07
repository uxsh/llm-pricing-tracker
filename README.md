# AI & LLM API Pricing & Model Economics Tracker

An automated data pipeline and Streamlit dashboard for comparing public LLM API prices, tracking catalog changes, and estimating workload costs. It uses public feeds; no API keys are required.

## Architecture

```text
OpenRouter API ─┐
                ├─> immutable daily JSON -> validate/reconcile -> DuckDB SCD2 -> Streamlit
LiteLLM JSON ───┘                                      └─ analytical views
```

- **Extract:** bounded HTTP retries, 90-second request timeout, Pydantic validation, and write-once JSON snapshots under `data/raw/YYYY-MM-DD/`.
- **Transform:** stable model IDs, provider metadata, cache/reasoning rates, token limits, aliases, free/meta-router flags, USD per 1M token prices, blended 3:1 cost, and context efficiency.
- **Load:** `data/warehouse.duckdb`, idempotent source/model upserts, SCD Type 2 `valid_from`/`valid_to`/`is_current` history, and pricing/catalog events.
- **Dashboard:** Streamlit reads only the DuckDB views `vw_current_model_economics`, `vw_price_change_changelog`, and `vw_provider_summary`; cached view reads refresh when the database changes.
- **Automation:** GitHub Actions runs tests, lint, and daily ETL, then retains raw/warehouse data as a workflow artifact.

## Requirements and setup

Python 3.11 or newer is required.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
```

## Run the pipeline

```powershell
llm-pricing-etl
```

The first run downloads the OpenRouter catalog and LiteLLM pricing JSON. Re-running on the same UTC date reuses immutable raw snapshots and does not add duplicate SCD or event rows.

## Launch the dashboard

```powershell
streamlit run src/dashboard/app.py
```

Use the sidebar to model monthly request volume, average input/output tokens, cache-hit rate, reasoning share, and free/meta-router inclusion. The simulator ranks models by estimated monthly USD cost.

## Quality checks

```powershell
pytest
ruff check .
```

## KPI definitions

- **Blended cost:** `(3 × input USD/1M + output USD/1M) / 4`, the 3:1 input/output weighted rate.
- **30-day price delta:** mean percentage change in repriced models' blended cost; additions and removals are separately visible in the changelog.
- **Context efficiency:** context tokens available per USD at the blended rate.
- **Provider and workload comparison:** paid-provider medians exclude free tiers and meta-routers by default; simulator inclusion is selectable.

Missing prices remain null rather than being treated as free. Normalized model aliases are retained as metadata, and LiteLLM's `sample_spec` is excluded from model counts.
