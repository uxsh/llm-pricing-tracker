"""Fetch and immutably persist validated daily source snapshots."""

import hashlib
import json
import os
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx

from pipeline.models import OpenRouterCatalog

OPENROUTER_URL = "https://openrouter.ai/api/v1/models"
LITELLM_URL = (
    "https://raw.githubusercontent.com/BerriAI/litellm/main/model_prices_and_context_window.json"
)


@dataclass(frozen=True)
class Snapshot:
    source_name: str
    snapshot_date: date
    payload_path: str
    payload_sha256: str
    fetched_at: datetime
    payload: dict[str, Any]


def _request(client: httpx.Client, url: str) -> bytes:
    for attempt in range(3):
        try:
            response = client.get(url)
            if response.status_code == 429 or response.status_code >= 500:
                response.raise_for_status()
            response.raise_for_status()
            return response.content
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 429 and exc.response.status_code < 500:
                raise
            if attempt == 2:
                raise
        except httpx.RequestError:
            if attempt == 2:
                raise
        time.sleep(2**attempt)
    raise RuntimeError(f"Unable to fetch source after retries: {url}")


def _validate_payload(source_name: str, payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError(f"{source_name} payload must be a JSON object")
    if source_name == "openrouter":
        OpenRouterCatalog.model_validate(payload)
    elif source_name == "litellm":
        if not payload:
            raise ValueError("LiteLLM payload is empty")
        for key, value in payload.items():
            if key != "sample_spec" and not isinstance(value, dict):
                raise ValueError(f"LiteLLM model entry {key!r} must be an object")
    else:
        raise ValueError(f"Unknown source: {source_name}")
    return payload


def _snapshot_path(raw_dir: Path, day: date, source_name: str) -> Path:
    filename = "openrouter_models.json" if source_name == "openrouter" else "litellm_prices.json"
    return raw_dir / day.isoformat() / filename


def _write_once(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        return
    with os.fdopen(descriptor, "wb") as target:
        target.write(content)


def extract_sources(snapshot_date: date, raw_dir: Path) -> list[Snapshot]:
    """Fetch both feeds, reusing today's immutable files on repeated executions."""
    endpoints = {"openrouter": OPENROUTER_URL, "litellm": LITELLM_URL}
    timeout = httpx.Timeout(90.0, connect=20.0)
    snapshots = []
    with httpx.Client(timeout=timeout, follow_redirects=True) as client:
        for source_name, url in endpoints.items():
            path = _snapshot_path(raw_dir, snapshot_date, source_name)
            content = path.read_bytes() if path.exists() else _request(client, url)
            _validate_payload(source_name, json.loads(content))
            _write_once(path, content)
            persisted = path.read_bytes()
            snapshots.append(
                Snapshot(
                    source_name=source_name,
                    snapshot_date=snapshot_date,
                    payload_path=str(path),
                    payload_sha256=hashlib.sha256(persisted).hexdigest(),
                    fetched_at=datetime.now(UTC),
                    payload=_validate_payload(source_name, json.loads(persisted)),
                )
            )
    return snapshots
