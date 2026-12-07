"""Pure normalization and reconciliation for source pricing records."""

import json
import math
from typing import Any

import pandas as pd

from pipeline.models import LiteLLMEntry, NormalizedModel, OpenRouterCatalog


def _price_per_million(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("Boolean values are invalid token prices")
    try:
        price = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid token price: {value!r}") from exc
    if price == -1:
        return None
    if not math.isfinite(price) or price < 0:
        raise ValueError(f"Token price must be finite and non-negative: {value!r}")
    return price * 1_000_000


def _positive_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"Token limit must be a non-negative integer: {value!r}")
    return value


def _provider(model_id: str, lite: LiteLLMEntry | None = None) -> str:
    if lite and lite.litellm_provider:
        return lite.litellm_provider
    return model_id.split("/", maxsplit=1)[0] if "/" in model_id else "unknown"


def _modalities(openrouter_model: Any, lite: LiteLLMEntry | None) -> str:
    architecture = openrouter_model.architecture if openrouter_model else {}
    items = set()
    for key in ("input_modalities", "output_modalities"):
        items.update(architecture.get(key) or [])
    if architecture.get("modality"):
        items.add(str(architecture["modality"]))
    if lite:
        items.update(lite.input_modalities or [])
        items.update(lite.output_modalities or [])
    return json.dumps(sorted(items))


def _normalized_record(
    model_id: str,
    openrouter_model: Any | None,
    lite_payload: dict[str, Any] | None,
) -> NormalizedModel:
    lite = LiteLLMEntry.model_validate(lite_payload) if lite_payload is not None else None
    pricing = openrouter_model.pricing if openrouter_model else {}

    def choose(key: str, lite_key: str) -> float | None:
        primary = pricing.get(key)
        if primary is not None:
            return _price_per_million(primary)
        return _price_per_million(getattr(lite, lite_key)) if lite else None

    input_price = choose("prompt", "input_cost_per_token")
    output_price = choose("completion", "output_cost_per_token")
    cache_price = choose("cache_read", "cache_read_input_token_cost")
    reasoning_price = choose("reasoning", "output_cost_per_reasoning_token")
    blend = (
        (3 * input_price + output_price) / 4
        if input_price is not None and output_price is not None
        else None
    )
    context = openrouter_model.context_length if openrouter_model else None
    if context is None and lite:
        context = lite.max_input_tokens
    context = _positive_int(context)
    efficiency = context * 1_000_000 / blend if context and blend else None
    free = (
        model_id.casefold().endswith(":free")
        or model_id.casefold() == "openrouter/free"
        or (input_price == 0 and output_price == 0)
    )
    meta = model_id.casefold().startswith("openrouter/")
    aliases = sorted(set(lite.aliases or [])) if lite else []
    model = NormalizedModel(
        model_key=model_id.casefold(),
        provider=_provider(model_id, lite),
        model_name=(openrouter_model.name or model_id) if openrouter_model else model_id,
        input_usd_per_1m=input_price,
        output_usd_per_1m=output_price,
        cache_read_usd_per_1m=cache_price,
        reasoning_usd_per_1m=reasoning_price,
        context_length=context,
        max_input_tokens=_positive_int(lite.max_input_tokens) if lite else None,
        max_output_tokens=_positive_int(lite.max_output_tokens) if lite else None,
        aliases=json.dumps(aliases),
        modalities=_modalities(openrouter_model, lite),
        is_free_tier=free,
        is_meta_router=meta,
        source="openrouter+litellm"
        if openrouter_model and lite
        else ("openrouter" if openrouter_model else "litellm"),
        blended_cost_usd_per_1m=blend,
        context_cost_efficiency=efficiency,
    )
    return model


def transform_payloads(
    openrouter_payload: dict[str, Any], litellm_payload: dict[str, Any]
) -> pd.DataFrame:
    """Reconcile validated catalogs and return one typed row per stable model ID."""
    catalog = OpenRouterCatalog.model_validate(openrouter_payload)
    openrouter = {item.id.casefold(): item for item in catalog.data}
    lite_entries: dict[str, dict[str, Any]] = {}
    for key, value in litellm_payload.items():
        if key == "sample_spec":
            continue
        lite_entries[key.casefold()] = value
    model_ids = sorted(set(openrouter) | set(lite_entries))
    if not model_ids:
        raise ValueError("No model records found in either source")
    records = [
        _normalized_record(
            model_id, openrouter.get(model_id), lite_entries.get(model_id)
        ).model_dump()
        for model_id in model_ids
    ]
    return pd.DataFrame(records)
