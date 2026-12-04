import hashlib
from pathlib import Path

import pytest

from biometrics.fetch_models import fetch_checked


def test_fetch_checked_rejects_wrong_bytes_without_replacing_existing_model(tmp_path, monkeypatch):
    target = tmp_path / "model.onnx"
    target.write_bytes(b"previous verified model")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, _size):
            if not hasattr(self, "used"):
                self.used = True
                return b"bad model"
            return b""

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: Response())
    with pytest.raises(ValueError, match="checksum mismatch"):
        fetch_checked("https://example.invalid/model", target, hashlib.sha256(b"expected").hexdigest())
    assert target.read_bytes() == b"previous verified model"
    assert list(tmp_path.iterdir()) == [target]


def test_fetch_checked_replaces_only_after_digest_matches(tmp_path, monkeypatch):
    target = tmp_path / "model.onnx"
    content = b"verified model"

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, _size):
            if not hasattr(self, "used"):
                self.used = True
                return content
            return b""

    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: Response())
    fetch_checked("https://example.invalid/model", target, hashlib.sha256(content).hexdigest())
    assert target.read_bytes() == content


def test_verified_existing_model_needs_no_network(tmp_path, monkeypatch):
    target = tmp_path / "model.onnx"
    target.write_bytes(b"verified model")
    monkeypatch.setattr("urllib.request.urlopen", lambda *_args, **_kwargs: pytest.fail("network used"))
    fetch_checked("https://example.invalid/model", target, hashlib.sha256(b"verified model").hexdigest())
