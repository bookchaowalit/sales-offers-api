"""Verify the release stamped into the installed Offers API."""

from importlib import import_module
from importlib.metadata import distribution
from pathlib import Path

import pytest
import uvicorn
from cellkit.testing import Harness
from fastapi import FastAPI
from fastapi.testclient import TestClient

PACKAGED = "0123456789abcdef0123456789abcdef01234567"
PROVIDER = "fedcba9876543210fedcba9876543210fedcba98"


@pytest.mark.parametrize(
    ("stamp", "provider", "expected"),
    [(PACKAGED, PROVIDER, PACKAGED), (None, PROVIDER, PROVIDER), (None, None, None)],
)
def test_health_reports_the_installed_release(
    stamp: str | None,
    provider: str | None,
    expected: str | None,
    cell_root: Path,
    tmp_path: Path,
    harness: Harness,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CELL_APP_ROOT", str(cell_root))
    monkeypatch.setenv("OFFERS_DB_MODE", "local")
    monkeypatch.setenv("OFFERS_JWT_PUBLIC_KEY_PEM", harness.public_key)
    monkeypatch.setenv("OFFERS_JWT_ISSUER", "empire-platform-dev")
    monkeypatch.setenv("EMPIRE_PLATFORM_URL", "https://platform.example.invalid")
    monkeypatch.setenv("GATEWAY_ASSERTION_MODE", "off")
    monkeypatch.setenv("PORT", "8000")
    for name in (
        "OFFERS_JWT_JWKS_URL",
        "OFFERS_JWT_IDENTITY_ISSUER",
        "OFFERS_JWT_IDENTITY_JWKS_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    if provider is None:
        monkeypatch.delenv("RAILWAY_GIT_COMMIT_SHA", raising=False)
    else:
        monkeypatch.setenv("RAILWAY_GIT_COMMIT_SHA", provider)

    command = distribution("offers").entry_points.select(group="console_scripts")[
        "offers-api"
    ]
    module = import_module(command.module)
    monkeypatch.setattr(module, "__file__", str(tmp_path / "server.py"))
    if stamp is not None:
        (tmp_path / "build-revision.txt").write_text(stamp + "\n", encoding="ascii")

    observed = []

    def serve(app: FastAPI, **kwargs: object) -> None:
        with TestClient(app) as client:
            response = client.get("/health")
            assert response.status_code == 200
            observed.append(response.json())

    monkeypatch.setattr(uvicorn, "run", serve)
    command.load()()
    assert observed == [{"status": "ok", "commit": expected}]
