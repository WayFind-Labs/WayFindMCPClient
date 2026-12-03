"""Versioned face embedding with pinned OpenCV YuNet and SFace model bytes.

This returns an advisory vector only. It does not declare identity or a match.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

MODEL_ID = "opencv-yunet-sface-int8-2021dec-v1"
VECTOR_FORMAT = "float32-l2-128-v1"
YUNET_SHA256 = "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"
SFACE_SHA256 = "2b0e941e6f16cc048c20aee0c8e31f569118f65d702914540f7bfdc14048d78a"
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 12_000_000


class FaceEmbeddingError(ValueError):
    pass


@dataclass(frozen=True)
class FaceEmbedding:
    model_id: str
    vector_format: str
    values: tuple[float, ...]
    face_pixels: tuple[int, int]


def _verify(path: Path, expected_sha256: str) -> None:
    if not path.is_file():
        raise FaceEmbeddingError(f"Model file is missing: {path.name}")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != expected_sha256:
        raise FaceEmbeddingError(f"Model checksum does not match: {path.name}")


class OpenCvFaceEmbedder:
    def __init__(self, yunet_path: Path, sface_path: Path) -> None:
        _verify(yunet_path, YUNET_SHA256)
        _verify(sface_path, SFACE_SHA256)
        self._detector = cv2.FaceDetectorYN.create(str(yunet_path), "", (320, 320), 0.9)
        self._recognizer = cv2.FaceRecognizerSF.create(str(sface_path), "")

    def embed(self, jpeg_bytes: bytes) -> FaceEmbedding:
        if not jpeg_bytes or len(jpeg_bytes) > MAX_IMAGE_BYTES:
            raise FaceEmbeddingError("Image is empty or too large")
        encoded = np.frombuffer(jpeg_bytes, dtype=np.uint8)
        image = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
        if image is None:
            raise FaceEmbeddingError("Image could not be decoded")
        height, width = image.shape[:2]
        if width * height > MAX_PIXELS:
            raise FaceEmbeddingError("Image is too large")
        self._detector.setInputSize((width, height))
        _, faces = self._detector.detect(image)
        if faces is None or len(faces) == 0:
            raise FaceEmbeddingError("No usable face was detected")
        if len(faces) != 1:
            raise FaceEmbeddingError("Image must contain one clear face")
        face = faces[0]
        face_width, face_height = int(face[2]), int(face[3])
        if face_width < 64 or face_height < 64:
            raise FaceEmbeddingError("Face is too small for comparison")
        aligned = self._recognizer.alignCrop(image, face)
        vector = np.asarray(self._recognizer.feature(aligned), dtype=np.float32).reshape(-1)
        if vector.size != 128 or not np.isfinite(vector).all():
            raise FaceEmbeddingError("Model returned an invalid vector")
        norm = float(np.linalg.norm(vector))
        if norm <= 0:
            raise FaceEmbeddingError("Model returned an empty vector")
        normalized = vector / norm
        return FaceEmbedding(MODEL_ID, VECTOR_FORMAT, tuple(float(value) for value in normalized),
                             (face_width, face_height))
