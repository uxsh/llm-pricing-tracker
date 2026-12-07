"""DuckDB table and analytical-view definitions."""

import duckdb


def create_warehouse_schema(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS source_snapshots (
            snapshot_date DATE NOT NULL,
            source_name VARCHAR NOT NULL,
            payload_path VARCHAR NOT NULL,
            payload_sha256 VARCHAR NOT NULL,
            fetched_at TIMESTAMPTZ NOT NULL,
            PRIMARY KEY (snapshot_date, source_name)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS model_economics (
            model_key VARCHAR NOT NULL,
            valid_from DATE NOT NULL,
            valid_to DATE,
            is_current BOOLEAN NOT NULL,
            event_reason VARCHAR NOT NULL,
            provider VARCHAR NOT NULL,
            model_name VARCHAR NOT NULL,
            input_usd_per_1m DOUBLE,
            output_usd_per_1m DOUBLE,
            cache_read_usd_per_1m DOUBLE,
            reasoning_usd_per_1m DOUBLE,
            context_length BIGINT,
            max_input_tokens BIGINT,
            max_output_tokens BIGINT,
            aliases VARCHAR NOT NULL,
            modalities VARCHAR NOT NULL,
            is_free_tier BOOLEAN NOT NULL,
            is_meta_router BOOLEAN NOT NULL,
            source VARCHAR NOT NULL,
            blended_cost_usd_per_1m DOUBLE,
            context_cost_efficiency DOUBLE,
            data_signature VARCHAR NOT NULL,
            PRIMARY KEY (model_key, valid_from)
        )
    """)
    connection.execute("""
        CREATE TABLE IF NOT EXISTS model_events (
            model_key VARCHAR NOT NULL,
            event_date DATE NOT NULL,
            event_type VARCHAR NOT NULL,
            provider VARCHAR NOT NULL,
            model_name VARCHAR NOT NULL,
            prior_input_usd_per_1m DOUBLE,
            new_input_usd_per_1m DOUBLE,
            prior_output_usd_per_1m DOUBLE,
            new_output_usd_per_1m DOUBLE,
            prior_blended_cost DOUBLE,
            new_blended_cost DOUBLE,
            PRIMARY KEY (model_key, event_date, event_type)
        )
    """)
    connection.execute("""
        CREATE OR REPLACE VIEW vw_current_model_economics AS
        SELECT * FROM model_economics WHERE is_current
    """)
    connection.execute("""
        CREATE OR REPLACE VIEW vw_price_change_changelog AS
        SELECT model_key, provider, model_name, event_date AS change_date,
               event_type, prior_input_usd_per_1m, new_input_usd_per_1m,
               prior_output_usd_per_1m, new_output_usd_per_1m,
               prior_blended_cost, new_blended_cost
        FROM model_events
    """)
    connection.execute("""
        CREATE OR REPLACE VIEW vw_provider_summary AS
        SELECT provider, count(*) AS model_count,
               count(*) FILTER (WHERE is_free_tier) AS free_model_count,
               median(blended_cost_usd_per_1m)
                   FILTER (WHERE NOT is_free_tier AND NOT is_meta_router)
                   AS paid_median_blended_cost,
               max(context_length) AS max_context_length
        FROM vw_current_model_economics
        GROUP BY provider
    """)
