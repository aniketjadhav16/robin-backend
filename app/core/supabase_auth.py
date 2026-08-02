import uuid
from functools import lru_cache

import jwt
from jwt import PyJWKClient, PyJWTError

from app.config import get_settings


class AuthenticatedUser:
    def __init__(self, id: uuid.UUID, email: str | None, claims: dict):
        self.id = id
        self.email = email
        self.claims = claims


class InvalidTokenError(Exception):
    pass


@lru_cache
def _get_jwks_client() -> PyJWKClient:
    return PyJWKClient(f"{get_settings().supabase_url}/auth/v1/.well-known/jwks.json")


def verify_supabase_jwt(token: str) -> AuthenticatedUser:
    """Verify a Supabase-issued access token and sets aud="authenticated" for
    logged-in users. FastAPI never issues tokens itself; it only verifies the
    ones Supabase Auth already handed the frontend.

    Newer Supabase projects sign with asymmetric keys (ES256) and publish the
    public key via a JWKS endpoint; older projects still sign with a shared
    HS256 secret. The algorithm in the token's own header decides which path
    to take, so this works against either kind of project without config.
    """
    settings = get_settings()
    try:
        # A few seconds of leeway absorbs ordinary clock drift between
        # Supabase's auth server (which sets iat/exp) and wherever this API
        # runs -- without it, a backend clock even slightly behind rejects
        # every freshly issued token as "not yet valid".
        alg = jwt.get_unverified_header(token).get("alg")
        if alg == "HS256":
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                leeway=30,
            )
        else:
            signing_key = _get_jwks_client().get_signing_key_from_jwt(token)
            payload = jwt.decode(
                token,
                signing_key.key,
                algorithms=["ES256", "RS256"],
                audience="authenticated",
                leeway=30,
            )
    except PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    except Exception as exc:  # JWKS lookup/network failures, unknown kid, etc.
        raise InvalidTokenError(str(exc)) from exc

    raw_user_id = payload.get("sub")
    if not raw_user_id:
        raise InvalidTokenError("Token missing 'sub' claim")
    try:
        user_id = uuid.UUID(raw_user_id)
    except ValueError as exc:
        raise InvalidTokenError("Token 'sub' claim is not a valid UUID") from exc

    return AuthenticatedUser(id=user_id, email=payload.get("email"), claims=payload)
