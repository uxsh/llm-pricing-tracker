"""Normalized model-row serialization and DuckDB insertion helpers."""

import hashlib
import json
from datetime import date
from typing import Any

import duckdb
import pandas as pd

MODEL_COLUMNS = [
    "model_key",
    "provider",
    "model_name",
    "input_usd_per_1m",
    "output_usd_per_1m",
    "cache_read_usd_per_1m",
    "reasoning_usd_per_1m",
    "context_length",
    "max_input_tokens",
    "max_output_tokens",
    "aliases",
    "modalities",
    "is_free_tier",
    "is_meta_router",
    "source",
    "blended_cost_usd_per_1m",
    "context_cost_efficiency",
]


def nullable_record(values: dict[str, Any]) -> dict[str, Any]:
    result = {}
    for key, value in values.items():
        if pd.isna(value):
            result[key] = None
        elif hasattr(value, "item"):
            result[key] = value.item()
        else:
            result[key] = value
    return result


def model_signature(record: dict[str, Any]) -> str:
    stable = {key: record[key] for key in MODEL_COLUMNS}
    encoded = json.dumps(stable, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def write_model(
    connection: duckdb.DuckDBPyConnection,
    record: dict[str, Any],
    snapshot_date: date,
    reason: str,
) -> None:
    columns = [
        "model_key",
        "valid_from",
        "valid_to",
        "is_current",
        "event_reason",
        *MODEL_COLUMNS[1:],
        "data_signature",
    ]
    values = [
        record["model_key"],
        snapshot_date,
        None,
        True,
        reason,
        *(record[column] for column in MODEL_COLUMNS[1:]),
        model_signature(record),
    ]
    placeholders = ", ".join("?" for _ in columns)
    connection.execute(
        f"INSERT OR REPLACE INTO model_economics ({', '.join(columns)}) VALUES ({placeholders})",
        values,
    )
