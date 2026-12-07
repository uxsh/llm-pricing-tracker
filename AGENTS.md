# Project Governance

## Stack and verification

- Python 3.11+
- ETL: `httpx`, `pydantic`, and `pandas`
- Analytical storage: DuckDB at `data/warehouse.duckdb`
- Dashboard: Streamlit
- Tests: `pytest`
- Lint: `ruff check .`

## Module boundaries

- `src/pipeline/extract.py`, `transform.py`, and `load.py` are separate modules. Keep extraction, transformation, and persistence responsibilities isolated; transformation functions should be pure.
- `src/dashboard/` may query analytical SQL views in DuckDB only. It must never read raw files or call source APIs.
- Tests belong in `tests/`.
- Keep every individual source, test, configuration, and documentation file under 200 lines. Split cohesive responsibilities when necessary.

## Reliability

- Validate external data and fail explicitly on invalid or incomplete inputs.
- Preserve immutable source snapshots under `data/raw/`.
- Make warehouse writes idempotent and preserve SCD Type 2 history.
- Follow the Two-Strike Rule: if a fix fails twice, stop editing the broken loop and rethink the root cause before trying again.
