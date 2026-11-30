from pms_app.config.database import resolve_database_url


def test_vercel_preview_does_not_fall_back_to_production_database(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("DATABASE_URL", "postgresql://prod-user:prod-pass@prod.example.test/prod")
    monkeypatch.setenv("POSTGRES_URL", "postgresql://prod-user:prod-pass@prod.example.test/prod")
    monkeypatch.delenv("PREVIEW_DATABASE_URL", raising=False)
    monkeypatch.delenv("PREVIEW_POSTGRES_URL", raising=False)

    assert resolve_database_url() is None


def test_vercel_preview_uses_only_dedicated_preview_database(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "preview")
    monkeypatch.setenv("DATABASE_URL", "postgresql://prod-user:prod-pass@prod.example.test/prod")
    monkeypatch.setenv(
        "PREVIEW_DATABASE_URL",
        "postgresql://preview-user:preview-pass@preview.example.test/preview",
    )

    resolved = resolve_database_url()
    assert resolved is not None
    assert "preview-user" in resolved
    assert "preview.example.test" in resolved
    assert "prod.example.test" not in resolved


def test_vercel_production_uses_production_database(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://prod-user:prod-pass@prod.example.test/prod",
    )
    monkeypatch.delenv("PREVIEW_DATABASE_URL", raising=False)

    resolved = resolve_database_url()
    assert resolved is not None
    assert "prod.example.test" in resolved
