from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import duckdb

from pipeline.extract import Snapshot
from pipeline.load import load_warehouse
from pipeline.transform import transform_payloads


def _snapshots(day: date) -> list[Snapshot]:
    return [
        Snapshot(
            source_name=name,
            snapshot_date=day,
            payload_path=f"data/raw/{day}/{name}.json",
            payload_sha256=f"hash-{name}",
            fetched_at=datetime.now(UTC),
            payload={},
        )
        for name in ("openrouter", "litellm")
    ]


def _models(input_price: str = "0.000001"):
    return transform_payloads(
        {
            "data": [
                {
                    "id": "openai/model",
                    "name": "Model",
                    "context_length": 32000,
                    "pricing": {"prompt": input_price, "completion": "0.000004"},
                },
                {
                    "id": "other/removed",
                    "pricing": {"prompt": "0.000001", "completion": "0.000002"},
                },
            ]
        },
        {},
    )


def test_load_is_idempotent_and_tracks_scd_changes_and_removals(tmp_path: Path) -> None:
    database = tmp_path / "warehouse.duckdb"
    first_day = date(2026, 12, 7)
    models = _models()
    snapshots = _snapshots(first_day)
    load_warehouse(models, snapshots, database)
    load_warehouse(models, snapshots, database)
    with duckdb.connect(str(database), read_only=True) as connection:
        assert connection.execute("SELECT count(*) FROM model_economics").fetchone()[0] == 2
        assert connection.execute("SELECT count(*) FROM source_snapshots").fetchone()[0] == 2
        assert connection.execute("SELECT count(*) FROM model_events").fetchone()[0] == 2
        assert (
            connection.execute("SELECT count(*) FROM vw_current_model_economics").fetchone()[0] == 2
        )

    next_day = first_day + timedelta(days=1)
    changed = _models("0.000002")
    changed = changed[changed["model_key"] == "openai/model"]
    load_warehouse(changed, _snapshots(next_day), database)
    with duckdb.connect(str(database), read_only=True) as connection:
        history = connection.execute(
            """SELECT valid_from, valid_to, is_current FROM model_economics
               WHERE model_key = 'openai/model' ORDER BY valid_from"""
        ).fetchall()
        assert history == [(first_day, next_day, False), (next_day, None, True)]
        assert (
            connection.execute(
                "SELECT count(*) FROM vw_price_change_changelog WHERE event_type = 'repriced'"
            ).fetchone()[0]
            == 1
        )
        assert (
            connection.execute(
                "SELECT count(*) FROM vw_price_change_changelog WHERE event_type = 'removed'"
            ).fetchone()[0]
            == 1
        )


def test_database_schema_uses_numeric_prices_and_nullable_missing_rates(tmp_path: Path) -> None:
    database = tmp_path / "warehouse.duckdb"
    day = date(2026, 12, 7)
    rows = transform_payloads({"data": [{"id": "x/model"}]}, {})
    load_warehouse(rows, _snapshots(day), database)
    with duckdb.connect(str(database), read_only=True) as connection:
        schema = {
            row[0]: row[1] for row in connection.execute("DESCRIBE model_economics").fetchall()
        }
        assert schema["input_usd_per_1m"] == "DOUBLE"
        assert schema["valid_from"] == "DATE"
        price = connection.execute(
            "SELECT input_usd_per_1m FROM vw_current_model_economics"
        ).fetchone()[0]
        assert price is None
