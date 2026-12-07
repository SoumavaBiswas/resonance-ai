"""Authentication & RBAC session endpoints."""

from fastapi import APIRouter, Depends

from app.api.deps import AnyAuthenticatedUser
from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import create_access_token, hash_password, verify_password
from app.schemas import LoginRequest, TokenResponse, UserProfile

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _demo_users(settings: Settings) -> dict[str, dict]:
    return {
        settings.demo_admin_email.lower(): {
            "email": settings.demo_admin_email,
            "password_hash": hash_password(settings.demo_admin_password),
            "role": "admin",
            "name": "Platform Admin",
        },
        "operator@feedbackai.local": {
            "email": "operator@feedbackai.local",
            "password_hash": hash_password(settings.demo_admin_password),
            "role": "operator",
            "name": "Guest Experience Operator",
        },
        "viewer@feedbackai.local": {
            "email": "viewer@feedbackai.local",
            "password_hash": hash_password(settings.demo_admin_password),
            "role": "viewer",
            "name": "Analytics Viewer",
        },
    }


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    users = _demo_users(settings)
    record = users.get(payload.email.strip().lower())
    if not record or not verify_password(payload.password, record["password_hash"]):
        raise UnauthorizedError("Invalid email or password")

    token = create_access_token(
        email=record["email"],
        role=record["role"],
        name=record["name"],
        settings=settings,
    )
    return TokenResponse(
        access_token=token,
        user=UserProfile(
            email=record["email"],
            role=record["role"],
            name=record["name"],
        ),
    )


@router.post("/demo-session", response_model=TokenResponse)
async def demo_session(
    settings: Settings = Depends(get_settings),
) -> TokenResponse:
    """Issue a demo admin session token when ALLOW_DEMO_AUTH=true."""
    if not settings.allow_demo_auth:
        raise ForbiddenError("Demo authentication is disabled in this environment")
    token = create_access_token(
        email=settings.demo_admin_email,
        role="admin",
        name="Platform Admin (Demo)",
        settings=settings,
    )
    return TokenResponse(
        access_token=token,
        user=UserProfile(
            email=settings.demo_admin_email,
            role="admin",
            name="Platform Admin (Demo)",
        ),
    )


@router.get("/me", response_model=UserProfile)
async def me(user: AnyAuthenticatedUser) -> UserProfile:
    return UserProfile(email=user.email, role=user.role, name=user.name)
