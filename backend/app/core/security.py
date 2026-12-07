"""Authentication, RBAC, password hashing, and webhook signature verification."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
import hashlib
import hmac
from typing import Annotated

import bcrypt
from fastapi import Depends, Header, Request
import jwt

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError


@dataclass(frozen=True)
class AuthenticatedUser:
    """Authenticated principal extracted from JWT or demo session."""

    email: str
    role: str  # "admin" | "operator" | "viewer"
    name: str


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify plaintext password against bcrypt hash."""
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


def create_access_token(
    *,
    email: str,
    role: str,
    name: str,
    settings: Settings | None = None,
) -> str:
    """Create a signed JWT access token."""
    cfg = settings or get_settings()
    now = datetime.now(UTC)
    payload = {
        "sub": email,
        "role": role,
        "name": name,
        "iat": now,
        "exp": now + timedelta(minutes=cfg.jwt_expire_minutes),
    }
    return jwt.encode(payload, cfg.jwt_secret_key, algorithm=cfg.jwt_algorithm)


def decode_access_token(token: str, settings: Settings | None = None) -> AuthenticatedUser:
    """Decode and validate a JWT access token."""
    cfg = settings or get_settings()
    try:
        payload = jwt.decode(
            token,
            cfg.jwt_secret_key,
            algorithms=[cfg.jwt_algorithm],
        )
        return AuthenticatedUser(
            email=str(payload["sub"]),
            role=str(payload.get("role", "operator")),
            name=str(payload.get("name", payload["sub"])),
        )
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid or expired authentication token") from exc


async def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """Extract authenticated user from Bearer token."""
    if not authorization:
        raise UnauthorizedError("Missing Authorization header")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise UnauthorizedError("Authorization header must use Bearer scheme")
    return decode_access_token(token, settings)


def require_roles(*allowed_roles: str):
    """Dependency factory enforcing RBAC roles."""

    async def _role_guard(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            raise ForbiddenError(
                f"Role '{user.role}' does not have permission for this action"
            )
        return user

    return _role_guard


def verify_hmac_signature(
    *,
    payload_bytes: bytes,
    provided_signature: str | None,
    secret: str,
) -> bool:
    """Verify HMAC-SHA256 webhook signature when secret is configured."""
    if not secret:
        return True
    if not provided_signature:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        payload_bytes,
        hashlib.sha256,
    ).hexdigest()
    cleaned = provided_signature.removeprefix("sha256=").strip()
    return hmac.compare_digest(expected, cleaned)


async def verify_webhook_secret_header(
    request: Request,
    secret: str,
    signature_header: str | None = None,
    token_query: str | None = None,
) -> bool:
    """Verify either HMAC body signature or shared webhook token."""
    if not secret:
        return True
    if token_query and hmac.compare_digest(token_query, secret):
        return True
    body = await request.body()
    return verify_hmac_signature(
        payload_bytes=body,
        provided_signature=signature_header,
        secret=secret,
    )
