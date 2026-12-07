"""API dependencies: correlation ID, rate limiting, and RBAC helpers."""

import time
from typing import Annotated

from fastapi import Depends, Header, Request
import redis.asyncio as aioredis

from app.core.config import Settings, get_settings
from app.core.exceptions import RateLimitExceededError
from app.core.security import AuthenticatedUser, get_current_user, require_roles

_in_memory_rate_buckets: dict[str, list[float]] = {}


async def enforce_rate_limit(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> None:
    """Fixed/sliding window rate limiter using Redis with in-memory fallback."""
    if settings.environment == "test":
        return

    client_ip = request.client.host if request.client else "unknown"
    key = f"rl:{client_ip}:{int(time.time() // 60)}"
    limit = settings.rate_limit_requests_per_minute

    try:
        client = aioredis.from_url(settings.redis_url, socket_connect_timeout=0.5)
        try:
            count = await client.incr(key)
            if count == 1:
                await client.expire(key, 65)
            if count > limit:
                raise RateLimitExceededError("Rate limit exceeded. Please retry in a minute.")
            return
        finally:
            await client.aclose()
    except RateLimitExceededError:
        raise
    except Exception:
        # In-memory fallback if Redis is not reachable locally
        now = time.time()
        bucket = [t for t in _in_memory_rate_buckets.get(client_ip, []) if now - t < 60.0]
        if len(bucket) >= limit:
            raise RateLimitExceededError("Rate limit exceeded. Please retry in a minute.")
        bucket.append(now)
        _in_memory_rate_buckets[client_ip] = bucket


OperatorOrAdmin = Annotated[
    AuthenticatedUser, Depends(require_roles("admin", "operator"))
]
AdminOnly = Annotated[AuthenticatedUser, Depends(require_roles("admin"))]
AnyAuthenticatedUser = Annotated[AuthenticatedUser, Depends(get_current_user)]
IdempotencyHeader = Annotated[str | None, Header(alias="Idempotency-Key")]
