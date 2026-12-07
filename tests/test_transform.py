import pandas as pd
import pytest
from pydantic import ValidationError

from pipeline.models import OpenRouterCatalog
from pipeline.transform import transform_payloads


def test_transform_normalizes_units_reconciles_metadata_and_excludes_template() -> None:
    openrouter = {
        "data": [
            {
                "id": "openai/gpt-4o",
                "name": "GPT-4o",
                "context_length": 128000,
                "architecture": {"input_modalities": ["text"], "output_modalities": ["text"]},
                "pricing": {"prompt": "0.0000025", "completion": "0.00001"},
            },
            {
                "id": "openai/demo:free",
                "pricing": {"prompt": "0", "completion": "0"},
            },
        ]
    }
    litellm = {
        "openai/gpt-4o": {
            "input_cost_per_token": 0.000001,
            "cache_read_input_token_cost": 0.0000005,
            "output_cost_per_reasoning_token": 0.000005,
            "max_input_tokens": 120000,
            "max_output_tokens": 16000,
            "aliases": ["gpt-4o-latest"],
        },
        "sample_spec": {"input_cost_per_token": 1.0},
    }

    frame = transform_payloads(openrouter, litellm).set_index("model_key")
    assert len(frame) == 2
    assert frame.loc["openai/gpt-4o", "input_usd_per_1m"] == pytest.approx(2.5)
    assert frame.loc["openai/gpt-4o", "output_usd_per_1m"] == pytest.approx(10.0)
    assert frame.loc["openai/gpt-4o", "cache_read_usd_per_1m"] == pytest.approx(0.5)
    assert frame.loc["openai/gpt-4o", "blended_cost_usd_per_1m"] == pytest.approx(4.375)
    assert frame.loc["openai/gpt-4o", "context_length"] == 128000
    assert frame.loc["openai/demo:free", "is_free_tier"]
    assert isinstance(frame.loc["openai/gpt-4o", "aliases"], str)
    assert pd.isna(frame.loc["openai/demo:free", "context_length"])


def test_invalid_catalog_shape_and_negative_prices_are_rejected() -> None:
    with pytest.raises(ValidationError):
        OpenRouterCatalog.model_validate({"data": [{"name": "missing id"}]})
    with pytest.raises(ValueError, match="non-negative"):
        transform_payloads(
            {"data": [{"id": "x/model", "pricing": {"prompt": "-2"}}]},
            {},
        )


def test_missing_prices_remain_null_not_zero() -> None:
    frame = transform_payloads({"data": [{"id": "x/model"}]}, {})
    assert pd.isna(frame.loc[0, "input_usd_per_1m"])
    assert pd.isna(frame.loc[0, "blended_cost_usd_per_1m"])


def test_openrouter_undisclosed_sentinel_and_meta_routers_are_not_paid_models() -> None:
    frame = transform_payloads(
        {"data": [{"id": "openrouter/auto", "pricing": {"prompt": "-1", "completion": "-1"}}]},
        {},
    )
    assert pd.isna(frame.loc[0, "input_usd_per_1m"])
    assert frame.loc[0, "is_meta_router"]
    assert not frame.loc[0, "is_free_tier"]
