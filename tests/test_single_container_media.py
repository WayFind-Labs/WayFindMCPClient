"""The single-container process boundary must not leak image credentials."""

from scripts import single_container


def test_media_secrets_reach_only_explicit_gateway_environment(monkeypatch):
    monkeypatch.setenv("MEDIA_ENCRYPTION_KEY", "synthetic-key")
    monkeypatch.setenv("MEDIA_S3_SECRET_KEY", "synthetic-object-secret")
    monkeypatch.setenv("MEDIA_S3_ACCESS_KEY", "synthetic-object-id")
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-llm-secret")
    monkeypatch.setenv("PUBLIC_TEST_FLAG", "visible")

    web = single_container.service_env()
    gateway = single_container.service_env(
        "MEDIA_ENCRYPTION_KEY", "MEDIA_S3_SECRET_KEY", "MEDIA_S3_ACCESS_KEY",
    )

    assert web["PUBLIC_TEST_FLAG"] == "visible"
    assert all(key not in web for key in (
        "MEDIA_ENCRYPTION_KEY", "MEDIA_S3_SECRET_KEY", "MEDIA_S3_ACCESS_KEY", "GROQ_API_KEY",
    ))
    assert gateway["MEDIA_ENCRYPTION_KEY"] == "synthetic-key"
    assert gateway["MEDIA_S3_SECRET_KEY"] == "synthetic-object-secret"


def test_image_mode_fails_before_start_without_required_storage_configuration(monkeypatch, capsys):
    for key in ("DATABASE_URL", "REDIS_URL", "GROQ_API_KEY", "SECRET_KEY", "SHELTER_BACKEND_API_KEY"):
        monkeypatch.setenv(key, "synthetic-value")
    monkeypatch.setenv("ENABLE_PRIVATE_MEDIA_UPLOADS", "true")
    for key in ("MEDIA_ENCRYPTION_KEY", "MEDIA_ENCRYPTION_KEY_ID", "MEDIA_S3_ENDPOINT",
                "MEDIA_S3_BUCKET", "MEDIA_S3_ACCESS_KEY", "MEDIA_S3_SECRET_KEY"):
        monkeypatch.delenv(key, raising=False)

    assert single_container.main() == 2
    output = capsys.readouterr().err
    assert "Missing private media environment variables" in output
    assert "MEDIA_S3_SECRET_KEY" in output
    assert "synthetic-value" not in output
