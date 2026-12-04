"""Fetch pinned model bytes into an isolated image at build time."""

from __future__ import annotations

import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

from biometrics.face_embedding import SFACE_SHA256, YUNET_SHA256


MODELS = (
    (
        "yunet.onnx",
        "https://huggingface.co/opencv/opencv_zoo/resolve/d4938dfc9d4ec5d098bfa33e98b3f3345a236586/models/face_detection_yunet/face_detection_yunet_2023mar.onnx",
        YUNET_SHA256,
    ),
    (
        "sface_int8.onnx",
        "https://huggingface.co/opencv/face_recognition_sface/resolve/89e1f6f89ab68a12ab974b5b65162abf464a461f/face_recognition_sface_2021dec_int8.onnx",
        SFACE_SHA256,
    ),
)


def fetch_checked(url: str, destination: Path, expected_sha256: str) -> None:
    if destination.is_file() and hashlib.sha256(destination.read_bytes()).hexdigest() == expected_sha256:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix=".model-", dir=destination.parent)
    digest = hashlib.sha256()
    try:
        with os.fdopen(fd, "wb") as output, urllib.request.urlopen(url, timeout=60) as response:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
                digest.update(chunk)
        if digest.hexdigest() != expected_sha256:
            raise ValueError(f"Model checksum mismatch: {destination.name}")
        os.replace(temporary, destination)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def main() -> None:
    model_dir = Path(os.environ.get("BIOMETRIC_MODEL_DIR", "/opt/wayfind/models"))
    for name, url, checksum in MODELS:
        fetch_checked(url, model_dir / name, checksum)


if __name__ == "__main__":
    main()
