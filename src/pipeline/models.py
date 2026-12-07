"""Validated source and normalized record schemas."""

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class OpenRouterModel(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str | None = None
    context_length: int | None = None
    architecture: dict[str, Any] = Field(default_factory=dict)
    pricing: dict[str, Any] = Field(default_factory=dict)


class OpenRouterCatalog(BaseModel):
    model_config = ConfigDict(extra="allow")

    data: list[OpenRouterModel]


class LiteLLMEntry(BaseModel):
    model_config = ConfigDict(extra="allow")

    input_cost_per_token: float | str | None = None
    output_cost_per_token: float | str | None = None
    cache_read_input_token_cost: float | str | None = None
    output_cost_per_reasoning_token: float | str | None = None
    max_input_tokens: int | None = None
    max_output_tokens: int | None = None
    litellm_provider: str | None = None
    mode: str | None = None
    input_modalities: list[str] | None = None
    output_modalities: list[str] | None = None
    aliases: list[str] | None = None


class NormalizedModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_key: str
    provider: str
    model_name: str
    input_usd_per_1m: float | None = None
    output_usd_per_1m: float | None = None
    cache_read_usd_per_1m: float | None = None
    reasoning_usd_per_1m: float | None = None
    context_length: int | None = None
    max_input_tokens: int | None = None
    max_output_tokens: int | None = None
    aliases: str
    modalities: str
    is_free_tier: bool
    is_meta_router: bool
    source: str
    blended_cost_usd_per_1m: float | None = None
    context_cost_efficiency: float | None = None
