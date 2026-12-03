"""The optional face service stays separate from public chat and matching."""

import os
from pathlib import Path
from types import SimpleNamespace

import pytest
from httpx import ASGITransport, AsyncClient

pytest.importorskip("cv2")

from biometrics.api import create_app
from biometrics.face_embedding import (
    MODEL_ID,
    VECTOR_FORMAT,
    FaceEmbedding,
    FaceEmbeddingError,
    OpenCvFaceEmbedder,
)


def test_model_checksum_rejects_untrusted_bytes(tmp_path):
    detector = tmp_path / "yunet.onnx"
    recognizer = tmp_path / "sface_int8.onnx"
    detector.write_bytes(b"not a model")
    recognizer.write_bytes(b"not a model")
    with pytest.raises(FaceEmbeddingError, match="checksum"):
        OpenCvFaceEmbedder(detector, recognizer)


@pytest.mark.asyncio
async def test_private_face_api_requires_key_and_returns_versioned_vector():
    fake = SimpleNamespace(embed=lambda _body: FaceEmbedding(
        model_id=MODEL_ID, vector_format=VECTOR_FORMAT,
        values=tuple([0.0] * 127 + [1.0]), face_pixels=(100, 100),
    ))
    app = create_app(embedder=fake, api_key="synthetic-private-key")
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        assert (await client.post("/internal/embeddings/face", content=b"image",
                                  headers={"content-type": "image/jpeg"})).status_code == 403
        response = await client.post(
            "/internal/embeddings/face", content=b"image",
            headers={"content-type": "image/jpeg", "X-Internal-Key": "synthetic-private-key"},
        )
        assert response.status_code == 200
        assert response.json()["model_id"] == MODEL_ID
        assert len(response.json()["values"]) == 128
        assert (await client.post(
            "/internal/embeddings/face", content=b"wrong",
            headers={"content-type": "image/png", "X-Internal-Key": "synthetic-private-key"},
        )).status_code == 422


def test_opt_in_real_model_embeds_only_one_clear_face():
    if os.environ.get("WAYFIND_RUN_BIOMETRIC_TESTS") != "1":
        pytest.skip("Set WAYFIND_RUN_BIOMETRIC_TESTS=1 with local official models and adult test image")
    models = Path(__file__).parent.parent / "biometrics" / "models"
    result = OpenCvFaceEmbedder(models / "yunet.onnx", models / "sface_int8.onnx").embed(
        (models / "lena.jpg").read_bytes()
    )
    assert result.model_id == MODEL_ID
    assert len(result.values) == 128
    assert abs(sum(value * value for value in result.values) - 1.0) < 1e-4
    import cv2
    import numpy as np

    blank = np.zeros((320, 320, 3), dtype=np.uint8)
    _, blank_jpeg = cv2.imencode(".jpg", blank)
    embedder = OpenCvFaceEmbedder(models / "yunet.onnx", models / "sface_int8.onnx")
    with pytest.raises(FaceEmbeddingError, match="No usable face"):
        embedder.embed(blank_jpeg.tobytes())
