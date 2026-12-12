"""JWT creation/verification, token hashing, and reviewer API key authentication."""

import hashlib
import hmac
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import Header, HTTPException, status
from jose import JWTError, jwt

from app.config import get_settings


def hash_token(token: str) -> str:
    """Return the SHA-256 hex digest of a raw session token."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_session_token(
    session_id: str,
    candidate_id: int,
    expires_at: datetime,
) -> str:
    """Sign a JWT session token using Python-JOSE.

    The JWT `exp` includes a generous audit/offline-recovery grace window so that
    late submissions can still be cryptographically authenticated against the
    session and handled by authoritative server-side `expires_at` timing rules.
    """
    settings = get_settings()
    settings.validate_secrets()

    now = datetime.now(timezone.utc)
    jwt_exp = expires_at + timedelta(days=7)
    payload = {
        "sub": session_id,
        "candidate_id": candidate_id,
        "jti": str(uuid.uuid4()),
        "iat": int(now.timestamp()),
        "exp": int(jwt_exp.timestamp()),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key,
        algorithm=settings.jwt_algorithm,
    )


def decode_session_token(token: str) -> dict:
    """Decode and validate a JWT session token."""
    settings = get_settings()
    settings.validate_secrets()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
        if not payload.get("sub"):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid session token claims.",
            )
        return payload
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session token.",
        ) from exc


def extract_bearer_token(authorization: str | None, fallback_token: str | None = None) -> str:
    """Extract JWT token from Authorization Bearer header or fallback field."""
    if authorization:
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() == "bearer" and credentials.strip():
            return credentials.strip()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Malformed Authorization header. Expected 'Bearer <token>'.",
        )
    if fallback_token and fallback_token.strip():
        return fallback_token.strip()
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Missing session authentication token.",
    )


def require_reviewer_auth(
    x_reviewer_key: str | None = Header(default=None, alias="X-Reviewer-Key"),
) -> str:
    """Verify the reviewer API key header using constant-time comparison."""
    settings = get_settings()
    settings.validate_secrets()

    if not x_reviewer_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Reviewer API key is required.",
        )
    if not hmac.compare_digest(x_reviewer_key.strip(), settings.reviewer_api_key):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid reviewer API key.",
        )
    return "reviewer"
