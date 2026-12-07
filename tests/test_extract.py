from pathlib import Path

import pytest

from pipeline.extract import _validate_payload, _write_once


def test_snapshot_writer_never_overwrites_existing_payload(tmp_path: Path) -> None:
    path = tmp_path / "snapshot.json"
    _write_once(path, b'{"value": 1}')
    _write_once(path, b'{"value": 2}')
    assert path.read_bytes() == b'{"value": 1}'


def test_source_payload_validation_rejects_drift() -> None:
    with pytest.raises(ValueError, match="must be a JSON object"):
        _validate_payload("litellm", [])
    with pytest.raises(ValueError, match="must be an object"):
        _validate_payload("litellm", {"unexpected": "scalar"})
    assert _validate_payload("openrouter", {"data": []}) == {"data": []}
