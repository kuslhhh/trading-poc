"""Authentication routes for the Fyers broker.

Future broker plug-in notes:
- Zerodha: redirect to `kiteconnect.KiteConnect.login_url()`.
- Upstox: redirect to the Upstox OAuth consent URL.
- Angel One: redirect to SmartAPI session-generation login flow.
- Kotak: redirect to the Kotak OAuth/session flow.
- Dhan: redirect to the Dhan auth/session flow.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import RedirectResponse

from brokers.fyers_adapter import FyersAdapter
from state import get_access_token, get_profile, get_refresh_token

router = APIRouter(tags=["auth"])
adapter = FyersAdapter()


def _extract_display_name(profile: dict | None) -> str:
    if not isinstance(profile, dict):
        return ""

    candidates = [
        profile,
        profile.get("data") if isinstance(profile.get("data"), dict) else {},
        profile.get("profile") if isinstance(profile.get("profile"), dict) else {},
        profile.get("result") if isinstance(profile.get("result"), dict) else {},
    ]
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        for key in ("name", "full_name", "client_name", "display_name", "email"):
            value = candidate.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


@router.get("/auth/fyers")
def auth_fyers() -> RedirectResponse:
    """Start the Fyers OAuth login flow by redirecting to the broker URL."""

    try:
        return RedirectResponse(url=adapter.get_auth_url(), status_code=302)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/auth/fyers/callback")
@router.get("/callback")
def auth_fyers_callback(
    auth_code: str | None = Query(default=None),
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
) -> RedirectResponse:
    """Exchange the Fyers auth code for an access token and return to the frontend."""

    token = auth_code or code
    if not token:
        raise HTTPException(status_code=400, detail="Missing auth_code/code query parameter.")

    try:
        adapter.generate_access_token(token)
        try:
            adapter.get_profile()
        except Exception:
            # Profile lookup is best-effort; token exchange is the important part.
            pass
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Fyers token exchange failed: {exc}") from exc

    return RedirectResponse(url="/", status_code=302)


@router.get("/auth/status")
def auth_status() -> dict:
    """Return the current auth state for the frontend header."""

    profile = get_profile() or {}
    if not profile and get_access_token():
        try:
            profile = adapter.get_profile() or {}
        except Exception:
            profile = {}
    display_name = _extract_display_name(profile)
    return {
        "authenticated": bool(get_access_token()),
        "access_token_present": bool(get_access_token()),
        "refresh_token_present": bool(get_refresh_token()),
        "profile": profile,
        "display_name": display_name,
    }


@router.post("/auth/refresh")
def auth_refresh() -> dict:
    """Refresh the FYERS access token using the stored refresh token."""

    try:
        data = adapter.refresh_access_token()
        try:
            profile = adapter.get_profile()
        except Exception:
            profile = get_profile() or {}
        return {
            "status": "ok",
            "message": "Access token refreshed",
            "profile": profile,
            "raw": data,
        }
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Token refresh failed: {exc}") from exc
