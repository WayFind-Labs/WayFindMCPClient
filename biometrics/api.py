"""Internal-only face embedding service; deliberately outside the chat graph."""

from __future__ import annotations

import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from pydantic import BaseModel

from biometrics.face_embedding import FaceEmbeddingError, OpenCvFaceEmbedder


class EmbeddingResponse(BaseModel):
    model_id: str
    vector_format: str
    values: list[float]
    face_pixels: tuple[int, int]


def create_app(embedder=None, api_key: str | None = None) -> FastAPI:
    configured_key = api_key if api_key is not None else os.getenv("BIOMETRIC_API_KEY", "")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if not configured_key:
            raise RuntimeError("BIOMETRIC_API_KEY is required")
        if embedder is None:
            model_dir = Path(os.environ.get("BIOMETRIC_MODEL_DIR", ""))
            if not model_dir.is_dir():
                raise RuntimeError("BIOMETRIC_MODEL_DIR is required")
            app.state.embedder = OpenCvFaceEmbedder(model_dir / "yunet.onnx", model_dir / "sface_int8.onnx")
        else:
            app.state.embedder = embedder
        yield

    app = FastAPI(title="Wayfind private face embedding", lifespan=lifespan)
    if embedder is not None:
        app.state.embedder = embedder

    @app.post("/internal/embeddings/face", response_model=EmbeddingResponse)
    async def embed_face(request: Request, x_internal_key: str | None = Header(default=None)) -> EmbeddingResponse:
        if not configured_key or not x_internal_key or not hmac.compare_digest(configured_key, x_internal_key):
            raise HTTPException(status_code=403, detail="Internal authorization required")
        if request.headers.get("content-type") != "image/jpeg":
            raise HTTPException(status_code=422, detail="Only normalized JPEG images are accepted")
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 10 * 1024 * 1024:
                raise HTTPException(status_code=413, detail="Image is too large")
        try:
            result = request.app.state.embedder.embed(bytes(body))
        except FaceEmbeddingError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return EmbeddingResponse(
            model_id=result.model_id, vector_format=result.vector_format,
            values=list(result.values), face_pixels=result.face_pixels,
        )

    return app


app = create_app()
