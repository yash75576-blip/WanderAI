import time
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from google.auth.exceptions import TransportError
from google.oauth2 import id_token
from jose import jwt

from app.core.config import settings

CLIENT_ID = "wanderai-test.apps.googleusercontent.com"


def make_key():
    """A private key, and the certificate Google would publish for it."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name, now = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "test")]), datetime.now(timezone.utc)
    certificate = (
        x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1)
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256())
    )
    private = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode()
    return private, certificate.public_bytes(serialization.Encoding.PEM).decode()


KEY, CERTIFICATE = make_key()
OTHER_KEY, _ = make_key()


@pytest.fixture(autouse=True)
def google(monkeypatch):
    """Everything is really checked, except that Google's published certificate is replaced by the test one."""
    monkeypatch.setattr(settings, "google_client_id", CLIENT_ID)
    monkeypatch.setattr(id_token, "_fetch_certs", lambda request, url: {"k1": CERTIFICATE})


def token(key=KEY, algorithm="RS256", **changes):
    now = int(time.time())
    claims = {
        "iss": "https://accounts.google.com", "aud": CLIENT_ID, "sub": "1001", "email": "Asha@gmail.com",
        "email_verified": True, "name": "Asha Rao", "iat": now, "exp": now + 3600,
    } | changes
    return jwt.encode({k: v for k, v in claims.items() if v is not None}, key, algorithm=algorithm, headers={"kid": "k1"})


def sign_in(client, credential, password=None):
    return client.post("/api/auth/google", json={"credential": credential, "password": password})


def test_first_sign_in_creates_one_account(client):
    first = sign_in(client, token())
    assert first.status_code == 200 and first.json()["user"]["email"] == "asha@gmail.com"
    headers = {"Authorization": f"Bearer {first.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["name"] == "Asha Rao"
    assert client.get("/api/preferences", headers=headers).status_code == 200
    # Google's number identifies the person, even after their address changes.
    again = sign_in(client, token(email="asha.new@gmail.com"))
    assert again.json()["user"]["id"] == first.json()["user"]["id"]


@pytest.mark.parametrize("credential", [
    token(aud="another-app.apps.googleusercontent.com"),
    token(iss="https://evil.example.com"),
    token(iss=None),
    token(exp=int(time.time()) - 60, iat=int(time.time()) - 3600),
    token(key=OTHER_KEY),
    token(key="shared-secret", algorithm="HS256"),
    token(email_verified=False),
    token(email_verified=None),
    token(email=None),
    token(sub=None),
    "not-a-token",
    "é.é.é",
])
def test_bad_tokens_are_refused(client, credential):
    assert sign_in(client, credential).status_code == 401


def test_existing_email_account_needs_its_password_once(client):
    owner = client.post(
        "/api/auth/register", json={"name": "Asha", "email": "asha@gmail.com", "password": "password123"}
    ).json()["user"]["id"]
    asked = sign_in(client, token())
    assert (asked.status_code, asked.json()["detail"]) == (409, "password_required")
    assert sign_in(client, token(), "wrong-password").status_code == 401
    assert sign_in(client, token()).status_code == 409  # still not connected
    assert sign_in(client, token(), "password123").json()["user"]["id"] == owner
    assert sign_in(client, token()).json()["user"]["id"] == owner
    login = client.post("/api/auth/login", json={"email": "asha@gmail.com", "password": "password123"})
    assert login.json()["user"]["id"] == owner


def test_google_account_has_no_password_to_guess(client):
    sign_in(client, token())
    for password in ("", "!", "None", "password123"):
        assert client.post("/api/auth/login", json={"email": "asha@gmail.com", "password": password}).status_code in (401, 422)
    again = client.post("/api/auth/register", json={"name": "X", "email": "asha@gmail.com", "password": "password123"})
    assert again.status_code == 409


def test_a_second_google_account_cannot_take_over_an_email(client):
    sign_in(client, token())
    assert sign_in(client, token(sub="2002")).status_code == 409


def test_not_set_up_or_offline(client, monkeypatch):
    assert client.get("/api/auth/google").json() == {"client_id": CLIENT_ID}

    def offline(request, url):
        raise TransportError("offline")

    monkeypatch.setattr(id_token, "_fetch_certs", offline)
    assert sign_in(client, token()).status_code == 503
    monkeypatch.setattr(settings, "google_client_id", "")
    assert client.get("/api/auth/google").json() == {"client_id": None}
    assert sign_in(client, token()).status_code == 503
