"""Idempotent DuckDB persistence with SCD Type 2 model history."""

from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from pipeline.extract import Snapshot
from pipeline.schema import create_warehouse_schema
from pipeline.source_snapshots import upsert_source_snapshots
from pipeline.warehouse_models import (
    MODEL_COLUMNS,
    model_signature,
    nullable_record,
    write_model,
)


def _log_event(
    connection: duckdb.DuckDBPyConnection,
    model_key: str,
    event_date: date,
    event_type: str,
    provider: str,
    model_name: str,
    prior: tuple[Any, Any, Any] | None,
    new: dict[str, Any] | None,
) -> None:
    prior_input, prior_output, prior_blended = prior or (None, None, None)
    new_input = new["input_usd_per_1m"] if new else None
    new_output = new["output_usd_per_1m"] if new else None
    new_blended = new["blended_cost_usd_per_1m"] if new else None
    connection.execute(
        """INSERT OR REPLACE INTO model_events VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            model_key,
            event_date,
            event_type,
            provider,
            model_name,
            prior_input,
            new_input,
            prior_output,
            new_output,
            prior_blended,
            new_blended,
        ],
    )


def _upsert_models(
    connection: duckdb.DuckDBPyConnection, models: pd.DataFrame, snapshot_date: date
) -> None:
    incoming = set(models["model_key"].astype(str))
    for values in models.to_dict(orient="records"):
        record = nullable_record(values)
        current = connection.execute(
            """SELECT valid_from, data_signature, event_reason, provider, model_name,
                      input_usd_per_1m, output_usd_per_1m, blended_cost_usd_per_1m
               FROM model_economics
               WHERE model_key = ? AND is_current""",
            [record["model_key"]],
        ).fetchone()
        signature = model_signature(record)
        if current and current[1] == signature:
            continue
        if current:
            if current[0] == snapshot_date:
                reason = current[2]
            else:
                connection.execute(
                    """UPDATE model_economics SET valid_to = ?, is_current = FALSE
                       WHERE model_key = ? AND is_current""",
                    [snapshot_date, record["model_key"]],
                )
                reason = "repriced"
                _log_event(
                    connection,
                    record["model_key"],
                    snapshot_date,
                    reason,
                    record["provider"],
                    record["model_name"],
                    current[5:8],
                    record,
                )
        else:
            reason = "introduced"
            _log_event(
                connection,
                record["model_key"],
                snapshot_date,
                reason,
                record["provider"],
                record["model_name"],
                None,
                record,
            )
        write_model(connection, record, snapshot_date, reason)
    current_keys = connection.execute(
        """SELECT model_key, provider, model_name, input_usd_per_1m,
                  output_usd_per_1m, blended_cost_usd_per_1m
           FROM model_economics WHERE is_current"""
    ).fetchall()
    for model_key, provider, model_name, input_price, output_price, blended in current_keys:
        if model_key not in incoming:
            connection.execute(
                """UPDATE model_economics
                   SET valid_to = ?, is_current = FALSE
                   WHERE model_key = ? AND is_current AND valid_from < ?""",
                [snapshot_date, model_key, snapshot_date],
            )
            _log_event(
                connection,
                model_key,
                snapshot_date,
                "removed",
                provider,
                model_name,
                (input_price, output_price, blended),
                None,
            )


def load_warehouse(models: pd.DataFrame, snapshots: list[Snapshot], database_path: Path) -> None:
    """Persist daily snapshots and model rows atomically; repeating is a no-op."""
    if models.empty:
        raise ValueError("Refusing to load an empty model catalog")
    if not snapshots:
        raise ValueError("At least one source snapshot is required")
    if len({snapshot.snapshot_date for snapshot in snapshots}) != 1:
        raise ValueError("All source snapshots in a load must have the same date")
    missing_columns = set(MODEL_COLUMNS) - set(models.columns)
    if missing_columns:
        raise ValueError(f"Normalized model data is missing columns: {sorted(missing_columns)}")
    if models["model_key"].duplicated().any():
        raise ValueError("Normalized model keys must be unique")
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = duckdb.connect(str(database_path))
    try:
        connection.execute("BEGIN TRANSACTION")
        create_warehouse_schema(connection)
        upsert_source_snapshots(connection, snapshots)
        _upsert_models(connection, models, snapshots[0].snapshot_date)
        connection.execute("COMMIT")
    except Exception:
        connection.execute("ROLLBACK")
        raise
    finally:
        connection.close()
