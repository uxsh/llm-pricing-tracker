# AI & LLM API Pricing & Model Economics Tracker

## Data sources

- OpenRouter public models API: `https://openrouter.ai/api/v1/models` (primary catalog and token pricing; no key required).
- LiteLLM community pricing JSON: `https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json` (secondary provider rates, cache/reasoning rates, aliases, and token limits; no key required).

Both sources are fetched over HTTPS with timeouts and bounded retries. Daily payloads are preserved under `data/raw/YYYY-MM-DD/` and are never overwritten.

## Business KPIs

1. Blended USD cost per 1M tokens for a 3:1 input/output workload, with optional cache-hit and reasoning-token assumptions.
2. 30-day price delta by model, including newly free models and catalog additions/deprecations.
3. Context-window-to-cost efficiency: available context tokens per USD of blended workload cost.
4. Provider pricing/catalog changelog and workload simulator ranking for user-selected monthly volumes.

## Warehouse schema

- `model_economics` (SCD Type 2): `model_key` (stable normalized model ID), `valid_from` (snapshot date), `valid_to` (exclusive end date, null while current), `is_current`, provider/model metadata, input/output/cache/reasoning prices in USD per 1M tokens, context/input/output limits, modalities, `is_free_tier`, `is_meta_router`, and source provenance. Composite primary key: (`model_key`, `valid_from`). At most one current row per `model_key`.
- `source_snapshots`: `snapshot_date`, `source_name`, `payload_path`, `payload_sha256`, and `fetched_at`. Composite primary key: (`snapshot_date`, `source_name`). Same-day re-runs do not create duplicate snapshot records.
- `model_events`: idempotent `model_key`, `event_date`, and `event_type` keyed changelog with prior/new prices for introduced, repriced, and removed models.
- `vw_current_model_economics`, `vw_price_change_changelog`, and `vw_provider_summary`: analytical views over SCD history and pricing events; dashboard access is restricted to these views.

Deduplicate normalized models by stable model ID, preferring the OpenRouter row for catalog/context metadata and using LiteLLM provider-direct rates where matching data is available. Do not count LiteLLM's `sample_spec` template as a model. Retain aliases as metadata rather than separate models. For unchanged economics, keep the current SCD row open; for changed economics, close it on the new snapshot date and insert exactly one current row.

## Edge cases and quality rules

- Normalize per-token rates and scientific notation to USD-per-1M fields; treat OpenRouter's `-1` undisclosed-price sentinel as null, reject other negative values, and never treat missing as zero.
- Mark `:free` variants and zero-priced offerings as free-tier; identify `openrouter/` meta-router records separately.
- Exclude free and meta-router records from paid-provider median summaries by default.
- Handle absent source fields, empty catalogs, malformed JSON, API throttling, transient errors, aliases, `sample_spec`, and very large LiteLLM payloads.
- Preserve source payloads as immutable daily files and prevent duplicate current SCD rows on repeated loads.
- Treat provider/model IDs case-consistently and guard against date boundaries, price changes to zero, and model disappearance/reappearance.
