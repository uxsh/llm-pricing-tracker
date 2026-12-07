"""Command-line entry point for the complete daily ETL."""

from datetime import UTC, datetime
from pathlib import Path

import duckdb

from pipeline.extract import extract_sources
from pipeline.load import load_warehouse
from pipeline.transform import transform_payloads


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    snapshot_date = datetime.now(UTC).date()
    snapshots = extract_sources(snapshot_date, root / "data" / "raw")
    payloads = {snapshot.source_name: snapshot.payload for snapshot in snapshots}
    models = transform_payloads(payloads["openrouter"], payloads["litellm"])
    database_path = root / "data" / "warehouse.duckdb"
    load_warehouse(models, snapshots, database_path)
    with duckdb.connect(str(database_path), read_only=True) as connection:
        current_count = connection.execute(
            "SELECT count(*) FROM vw_current_model_economics"
        ).fetchone()[0]
        history_count = connection.execute("SELECT count(*) FROM model_economics").fetchone()[0]
    print(
        f"ETL complete for {snapshot_date}: {len(models)} normalized models, "
        f"{current_count} current, {history_count} historical rows."
    )


if __name__ == "__main__":
    main()
