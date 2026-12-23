# Verifies the Supabase access token on every protected request

import logging
from functools import lru_cache
from uuid import UUID

import jwt
import requests
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import SUPABASE_ANON_KEY, SUPABASE_URL

logger = logging.getLogger(__name__)
_bearer = HTTPBearer(auto_error=False)

SIGNING_KEY_ALGORITHMS = ["ES256", "RS256"]
AUDIENCE = "authenticated"


class InvalidToken(Exception):
    """The token is missing, forged, expired or not meant for this API."""


class AuthUnavailable(Exception):
    """The token could not be checked, so the request must not be let through."""


@lru_cache(maxsize=1)
def _jwks_client() -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"{SUPABASE_URL}/auth/v1/.well-known/jwks.json", timeout=10)


def _verify_with_signing_key(token: str) -> str:
    try:
        key = _jwks_client().get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=SIGNING_KEY_ALGORITHMS,
            audience=AUDIENCE,
            issuer=f"{SUPABASE_URL}/auth/v1",
            options={"require": ["exp", "sub", "aud", "iss"]},
        )
    except jwt.PyJWKClientConnectionError as error:
        raise AuthUnavailable("Could not reach Supabase to load its signing keys.") from error
    except jwt.PyJWTError as error:
        raise InvalidToken(str(error)) from error
    return claims["sub"]


def _verify_with_auth_server(token: str) -> str:
    """Older Supabase projects sign with a shared secret (HS256), so ask Supabase instead."""
    if not SUPABASE_ANON_KEY:
        raise AuthUnavailable("Set SUPABASE_ANON_KEY: this Supabase project signs tokens with HS256.")
    try:
        response = requests.get(
            f"{SUPABASE_URL}/auth/v1/user",
            headers={"apikey": SUPABASE_ANON_KEY, "Authorization": f"Bearer {token}"},
            timeout=10,
        )
    except requests.RequestException as error:
        raise AuthUnavailable("Could not reach Supabase to check the token.") from error
    if response.status_code in (401, 403):
        raise InvalidToken("Supabase rejected the token.")
    if response.status_code != 200:
        raise AuthUnavailable(f"Supabase answered {response.status_code} when checking the token.")
    return response.json().get("id", "")


def verify_token(token: str) -> str:
    """Return the Supabase user ID the token belongs to."""
    try:
        algorithm = jwt.get_unverified_header(token).get("alg")
    except jwt.PyJWTError as error:
        raise InvalidToken(str(error)) from error

    if algorithm != "HS256" and algorithm not in SIGNING_KEY_ALGORITHMS:
        raise InvalidToken("Unsupported signing algorithm.")
    if not SUPABASE_URL:
        raise AuthUnavailable("Set SUPABASE_URL in backend/.env.")

    # The header only picks which check runs. Both checks verify the signature.
    if algorithm == "HS256":
        user_id = _verify_with_auth_server(token)
    else:
        user_id = _verify_with_signing_key(token)
    try:
        return str(UUID(user_id))
    except (TypeError, ValueError, AttributeError) as error:
        raise InvalidToken("The token has no valid user ID.") from error


def get_current_user_id(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> str:
    try:
        if credentials is None:
            raise InvalidToken("No bearer token was sent.")
        return verify_token(credentials.credentials)
    except InvalidToken as error:
        logger.info("Rejected a request: %s", error)
        raise HTTPException(
            status_code=401,
            detail="Sign in to Sift to continue.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from error
    except AuthUnavailable as error:
        logger.error("Could not verify a token: %s", error)
        raise HTTPException(
            status_code=503,
            detail="Sift could not check your sign-in. Check the backend logs and try again.",
        ) from error
