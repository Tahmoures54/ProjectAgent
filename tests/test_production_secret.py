from types import SimpleNamespace

import pytest

from pms_app import _warn_insecure_secret


@pytest.mark.parametrize(
    "secret",
    [
        "",
        "dev-secret-change-me",
        "replace-with-a-secure-secret-key",
        "short",
    ],
)
def test_production_rejects_missing_or_weak_secret(secret):
    app = SimpleNamespace(config={"SECRET_KEY": secret})

    with pytest.raises(RuntimeError, match="Unsafe SECRET_KEY"):
        _warn_insecure_secret(app, cfg="production")


def test_production_accepts_long_random_secret():
    app = SimpleNamespace(
        config={"SECRET_KEY": "a-unique-random-secret-value-with-more-than-32-chars"}
    )

    _warn_insecure_secret(app, cfg="production")


def test_development_does_not_require_production_secret():
    app = SimpleNamespace(config={"SECRET_KEY": "dev-secret-change-me"})

    _warn_insecure_secret(app, cfg="development")
