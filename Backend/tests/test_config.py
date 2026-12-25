import pytest

from app.core.config import Settings


@pytest.mark.parametrize("given, used", [
    ("postgresql://u:p@host/db?sslmode=require", "postgresql+psycopg://u:p@host/db?sslmode=require"),
    ("postgres://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ("postgresql+psycopg://u:p@host/db", "postgresql+psycopg://u:p@host/db"),
    ("sqlite:///./x.db", "sqlite:///./x.db"),
])
def test_database_addresses_from_hosts_work(given, used):
    assert Settings(database_url=given).database_url == used


def test_online_needs_a_private_key():
    with pytest.raises(ValueError):
        Settings(app_env="production", jwt_secret_key="")
