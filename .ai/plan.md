# Build Plan

- [x] Step 1: Set up the Python package, dependencies, configuration, and test/lint conventions.
- [x] Step 2: Extract both public pricing feeds with retries, validation, and immutable daily raw snapshots.
- [x] Step 3: Normalize and reconcile source records into typed model economics and calculate comparable workload metrics.
- [x] Step 4: Load snapshots and model economics into DuckDB with idempotent SCD Type 2 history and analytical views.
- [x] Step 5: Build the Streamlit dashboard, schedule daily ETL with GitHub Actions, document operation, and verify tests plus a live run.
