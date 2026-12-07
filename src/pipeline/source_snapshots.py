"""Idempotent persistence of daily source-snapshot metadata."""

import duckdb

from pipeline.extract import Snapshot


def upsert_source_snapshots(
    connection: duckdb.DuckDBPyConnection, snapshots: list[Snapshot]
) -> None:
    for snapshot in snapshots:
        connection.execute(
            """INSERT OR IGNORE INTO source_snapshots
               VALUES (?, ?, ?, ?, ?)""",
            [
                snapshot.snapshot_date,
                snapshot.source_name,
                snapshot.payload_path,
                snapshot.payload_sha256,
                snapshot.fetched_at,
            ],
        )
