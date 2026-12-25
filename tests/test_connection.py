import os
import ssl

import pytest

from app.db.connection import connect_options, database_url
from deploy.start import configure


def test_direct_url_preserves_credentials_and_requires_verified_tls():
    url = database_url(
        "postgresql://user:a%40b@ep-demo.aws.neon.tech/ndr?sslmode=require"
    )
    context = connect_options(url, 15)["ssl"]
    assert isinstance(context, ssl.SSLContext)
    assert context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED
    assert url.password == "a@b"
    assert url.drivername == "postgresql+asyncpg"
    assert url.query == {"ssl": "verify-full"}
    assert database_url("postgres://localhost/ndr").query == {}


@pytest.mark.parametrize(
    "url",
    [
        "postgresql://ep-demo-pooler.aws.neon.tech/ndr",
        "postgresql://ep-demo.aws.neon.tech/ndr?channel_binding=require",
        "postgresql://ep-demo.aws.neon.tech/ndr?host=other",
    ],
)
def test_reject_incompatible_settings(url):
    with pytest.raises(ValueError):
        database_url(url)


def test_cutover_keeps_vault_identity(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgres://localhost/old")
    monkeypatch.setenv("SECRET", "temporary")
    monkeypatch.setenv("VAULT_SEED", "test-only")
    configure()
    secret = os.environ["SECRET"]
    monkeypatch.setenv("VAULT_SEED", "test-only")
    target = "postgresql://ep-demo.aws.neon.tech/ndr"
    monkeypatch.setenv("NEON_DATABASE_URL", target)
    configure()
    assert os.environ["DATABASE_URL"] == target
    assert os.environ["SECRET"] == secret
