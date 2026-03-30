"""Shared in-memory state for the broker POC."""

broker_state = {"access_token": None}
access_token = None
refresh_token = None
profile = None


def set_access_token(token: str | None) -> None:
    """Store the current FYERS access token in simple shared memory."""

    global access_token
    access_token = token
    broker_state["access_token"] = token


def set_refresh_token(token: str | None) -> None:
    """Store the current FYERS refresh token in simple shared memory."""

    global refresh_token
    refresh_token = token
    broker_state["refresh_token"] = token


def set_profile(value: dict | None) -> None:
    """Store the current FYERS profile in simple shared memory."""

    global profile
    profile = value
    broker_state["profile"] = value


def get_access_token() -> str | None:
    """Return the stored FYERS access token if authentication completed."""

    return broker_state.get("access_token")


def get_refresh_token() -> str | None:
    """Return the stored FYERS refresh token if authentication completed."""

    return broker_state.get("refresh_token")


def get_profile() -> dict | None:
    """Return the stored FYERS profile if available."""

    return broker_state.get("profile")
