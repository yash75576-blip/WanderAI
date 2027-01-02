"""Checks a Google sign-in. Only the public client ID is needed, never a client secret."""
from dataclasses import dataclass

from app.core.config import settings


class InvalidGoogleToken(ValueError):
    pass


class GoogleUnavailable(RuntimeError):
    pass


@dataclass
class GoogleAccount:
    id: str  # Google's permanent number for the account. The email address can change.
    email: str
    name: str


def verify_google_token(token: str) -> GoogleAccount:
    """Google's library checks the signature, the expiry, the issuer, and that the token was made for this app."""
    if not settings.google_client_id:
        raise GoogleUnavailable("Google sign-in is not set up")  # never verify without an audience
    # Loaded on first use, because a small server starts noticeably faster without them.
    import requests
    from google.auth.exceptions import GoogleAuthError, TransportError
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token

    try:
        with requests.Session() as session:
            claims = id_token.verify_oauth2_token(
                token, Request(session), settings.google_client_id, clock_skew_in_seconds=10
            )
    except TransportError as exc:
        raise GoogleUnavailable("Google could not be reached") from exc
    except (ValueError, KeyError, GoogleAuthError) as exc:
        raise InvalidGoogleToken("Invalid Google sign-in") from exc
    email = str(claims.get("email") or "").strip().lower()
    if not claims.get("sub") or not email or claims.get("email_verified") is not True:
        raise InvalidGoogleToken("Google has not confirmed this email address")
    name = str(claims.get("name") or "").strip() or email.split("@")[0]
    return GoogleAccount(id=str(claims["sub"]), email=email, name=name[:120])
