# Isolated face embedding experiment

The internal service reads normalized JPEG bytes and returns one 128-value,
L2-normalized face vector. It does not search cases, name a child, decide a
match, or contact anyone. It is not included in the prototype Docker/Render
deployment. The `BIOMETRIC_API_KEY` header is required on its only endpoint.

`Dockerfile.biometric` is an opt-in private image for this service. It installs
the locked `biometrics` extra and fetches version-pinned model files during the
build, verifying their SHA-256 checksums before use. The model service remains
separate from the prototype image. A gateway image can run the queue worker
with `python -m services.face_embedding_worker` only after private S3 storage,
keys, and the model service are configured. Neither process is enabled by
default. Docker is unavailable on the current development host, so the image
build and runtime deployment still require verification.

Models are loaded from `BIOMETRIC_MODEL_DIR` and checked against fixed SHA-256
digests before use. Model files and test photos are excluded from Git.

| File | Source | SHA-256 |
| --- | --- | --- |
| `yunet.onnx` | [OpenCV YuNet](https://huggingface.co/opencv/face_detection_yunet/tree/main) | `8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4` |
| `sface_int8.onnx` | [OpenCV SFace int8](https://huggingface.co/opencv/face_recognition_sface/tree/main) | `2b0e941e6f16cc048c20aee0c8e31f569118f65d702914540f7bfdc14048d78a` |

OpenCV's [SFace model directory](https://github.com/opencv/opencv_zoo/tree/main/models/face_recognition_sface)
lists its files under Apache 2.0. The service uses the models only for an
isolated technical experiment. Child-age performance, false positives,
cross-camera variation, and consented evaluation remain unverified.

Install the optional `biometrics` extra and set the model directory
and a private API key. Run `uvicorn biometrics.api:app --host 127.0.0.1 --port
8100`. Send a normalized JPEG to `POST /internal/embeddings/face` with
`X-Internal-Key`. Never expose this service or its returned vector publicly.

The local real-model test uses OpenCV's standard adult sample image and a
synthetic blank image. It confirms the model loads and rejects a no-face image;
it does not establish child matching accuracy. Set
`WAYFIND_RUN_BIOMETRIC_TESTS=1` to run it with local ignored models.

A finger photo is stored as media but is not fed to this face model. A generic
phone photo must not be called a verified fingerprint scan or match.
