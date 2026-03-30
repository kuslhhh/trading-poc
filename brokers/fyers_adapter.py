"""Fyers broker adapter built on top of `fyers-apiv3`.

Future broker plug-in notes:
- Zerodha: map `get_auth_url()` to `kiteconnect.KiteConnect.login_url()`, `get_historical_data()` to `kite.historical_data()`,
  and `subscribe_ticks()` to `KiteTicker`.
- Upstox: map auth and data to `upstox-python-sdk`, `HistoryApi`, and `MarketDataStreamer`.
- Angel One: map auth/data to `SmartConnect` and `SmartWebsocket`.
- Kotak: map to the Kotak SDK's auth, historical, and market websocket calls.
- Dhan: map to the `dhanhq` SDK REST and websocket equivalents.
"""

from __future__ import annotations

import hashlib
import json
import threading
from datetime import datetime, timezone
from typing import Callable, Iterable

import requests
from fyers_apiv3 import fyersModel
from fyers_apiv3.FyersWebsocket import data_ws

from brokers.base import BrokerAdapter
from config import settings
from state import broker_state, get_refresh_token, set_access_token, set_profile, set_refresh_token

FYERS_REFRESH_TOKEN_URL = "https://api-t1.fyers.in/api/v3/validate-refresh-token"


class FyersAdapter(BrokerAdapter):
    """Fyers implementation of the broker adapter contract."""

    def __init__(self) -> None:
        self._client_id = settings.fyers_app_id
        self._secret_key = settings.fyers_secret_key
        self._redirect_uri = settings.fyers_redirect_uri
        self._socket = None
        self._socket_thread: threading.Thread | None = None
        self._subscribed_symbols: list[str] = []
        self._tick_callback: Callable[[dict], None] | None = None

    def _access_token(self) -> str:
        access_token = broker_state.get("access_token")
        if not access_token:
            raise RuntimeError("No Fyers access token is stored yet. Authenticate first via /auth/fyers.")
        return access_token

    def _client(self) -> fyersModel.FyersModel:
        """Create a Fyers REST client for authenticated calls."""

        return fyersModel.FyersModel(
            token=self._access_token(),
            is_async=False,
            client_id=self._client_id,
            log_path="",
        )

    @staticmethod
    def _to_unix_seconds(value: int | str | datetime) -> int:
        if isinstance(value, int):
            return value
        if isinstance(value, datetime):
            dt = value if value.tzinfo else value.replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        return int(value)

    @staticmethod
    def _normalize_candle(candle: Iterable) -> dict:
        values = list(candle)
        return {
            "t": int(values[0]),
            "o": float(values[1]),
            "h": float(values[2]),
            "l": float(values[3]),
            "c": float(values[4]),
            "v": int(values[5]) if len(values) > 5 and values[5] is not None else 0,
        }

    @staticmethod
    def _extract_items(payload: dict, keys: tuple[str, ...]) -> list:
        for key in keys:
            value = payload.get(key)
            if isinstance(value, list):
                return value
        return []

    @staticmethod
    def _extract_quote_symbol(item: dict, fallback: str = "") -> str:
        for key in ("symbol", "s", "n", "ticker", "sym"):
            value = item.get(key)
            if isinstance(value, str) and value:
                return value
        return fallback

    @staticmethod
    def _extract_nested(item: dict, keys: tuple[str, ...]) -> dict:
        for key in keys:
            value = item.get(key)
            if isinstance(value, dict):
                return value
        return item

    @staticmethod
    def _normalize_tick(message: dict | str) -> dict | None:
        if isinstance(message, str):
            try:
                message = json.loads(message)
            except json.JSONDecodeError:
                return None

        if not isinstance(message, dict):
            return None

        symbol = (
            message.get("symbol")
            or message.get("s")
            or message.get("ticker")
            or message.get("symbol_name")
            or ""
        )
        ltp = message.get("ltp", message.get("lp", message.get("last_traded_price")))
        volume = message.get("volume", message.get("vol", message.get("v", 0)))
        timestamp = message.get("timestamp", message.get("ts", message.get("time", 0)))

        if ltp is None:
            return None

        try:
            return {
                "symbol": str(symbol),
                "ltp": float(ltp),
                "volume": int(float(volume)) if volume is not None else 0,
                "timestamp": int(float(timestamp)) if timestamp is not None else 0,
            }
        except (TypeError, ValueError):
            return None

    def get_auth_url(self) -> str:
        """Return the Fyers login URL for OAuth approval."""

        session = fyersModel.SessionModel(
            client_id=self._client_id,
            secret_key=self._secret_key,
            redirect_uri=self._redirect_uri,
            response_type="code",
            grant_type="authorization_code",
            state="broker-poc",
        )
        return session.generate_authcode()

    def generate_access_token(self, auth_code: str) -> str:
        """Exchange the Fyers auth code for an access token and store it in shared state."""

        session = fyersModel.SessionModel(
            client_id=self._client_id,
            secret_key=self._secret_key,
            redirect_uri=self._redirect_uri,
            response_type="code",
            grant_type="authorization_code",
            state="broker-poc",
        )
        session.set_token(auth_code)
        response = session.generate_token()

        access_token = None
        if isinstance(response, dict):
            access_token = response.get("access_token") or response.get("token")
        elif isinstance(response, str):
            access_token = response

        if not access_token:
            raise RuntimeError(f"Could not extract access token from Fyers response: {response!r}")

        set_access_token(access_token)
        if isinstance(response, dict):
            set_refresh_token(response.get("refresh_token") or response.get("refreshToken"))
        return access_token

    def get_profile(self) -> dict:
        """Fetch the current authenticated Fyers profile."""

        profile = self._client().get_profile()
        if isinstance(profile, dict):
            set_profile(profile)
        return profile

    def refresh_access_token(self) -> dict:
        """Refresh FYERS credentials using the stored refresh token."""

        refresh = get_refresh_token()
        if not refresh:
            raise RuntimeError("No FYERS refresh token is stored yet.")

        payload = {
            "grant_type": "refresh_token",
            "appIdHash": hashlib.sha256(f"{self._client_id}:{self._secret_key}".encode()).hexdigest(),
            "refresh_token": refresh,
        }

        response = requests.post(
            FYERS_REFRESH_TOKEN_URL,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        data = response.json()
        if not response.ok:
            raise RuntimeError(data.get("message") or data.get("error") or str(data))

        access_token = data.get("access_token") or data.get("accessToken")
        refresh_token = data.get("refresh_token") or data.get("refreshToken") or refresh
        if not access_token:
            raise RuntimeError(f"Could not extract access token from FYERS refresh response: {data!r}")

        set_access_token(access_token)
        set_refresh_token(refresh_token)
        return data

    def get_historical_data(
        self, symbol: str, resolution: str, date_from: int, date_to: int
    ) -> list[dict]:
        """Fetch and normalize historical candles from Fyers."""

        fyers = self._client()
        resolution = "D" if resolution == "1D" else resolution
        payload = {
            "symbol": symbol,
            "resolution": resolution,
            "date_format": "0",
            "range_from": str(self._to_unix_seconds(date_from)),
            "range_to": str(self._to_unix_seconds(date_to)),
            "cont_flag": "1",
        }
        response = fyers.history(data=payload)

        candles = []
        if isinstance(response, dict):
            if response.get("s") in {"error", "ERROR"}:
                raise RuntimeError(response.get("message") or response.get("error") or str(response))
            items = self._extract_items(response, ("candles", "data", "result"))
            candles = [self._normalize_candle(item) for item in items if isinstance(item, (list, tuple))]
        elif isinstance(response, list):
            candles = [self._normalize_candle(item) for item in response if isinstance(item, (list, tuple))]

        return candles

    def get_quotes(self, symbols: list[str]) -> list[dict]:
        """Fetch and normalize quote snapshots for the requested symbols."""

        fyers = self._client()
        response = fyers.quotes(data={"symbols": ",".join(symbols)})

        quotes: list[dict] = []
        if isinstance(response, dict):
            if response.get("s") in {"error", "ERROR"}:
                raise RuntimeError(response.get("message") or response.get("error") or str(response))
            items = self._extract_items(response, ("d", "data", "result", "quotes"))
            if not items and any(isinstance(v, dict) for v in response.values()):
                items = [v for v in response.values() if isinstance(v, dict)]
            for item in items:
                if isinstance(item, dict):
                    nested = self._extract_nested(item, ("v", "value", "quote"))
                    symbol = self._extract_quote_symbol(item, fallback=str(item.get("symbol", "")))
                    quotes.append(
                        {
                            "symbol": symbol,
                            "ltp": float(nested.get("lp", nested.get("ltp", 0.0)) or 0.0),
                            "volume": int(float(nested.get("volume", nested.get("vol", 0)) or 0)),
                            "timestamp": int(float(nested.get("timestamp", nested.get("ts", 0)) or 0)),
                            "raw": item,
                        }
                    )
        elif isinstance(response, list):
            for item in response:
                if isinstance(item, dict):
                    nested = self._extract_nested(item, ("v", "value", "quote"))
                    symbol = self._extract_quote_symbol(item)
                    quotes.append(
                        {
                            "symbol": symbol,
                            "ltp": float(nested.get("lp", nested.get("ltp", 0.0)) or 0.0),
                            "volume": int(float(nested.get("volume", nested.get("vol", 0)) or 0)),
                            "timestamp": int(float(nested.get("timestamp", nested.get("ts", 0)) or 0)),
                            "raw": item,
                        }
                    )
        return quotes

    def place_order(
        self, symbol: str, qty: int, side: str, order_type: str = "MARKET", price: float | None = None
    ) -> dict:
        """Place a buy or sell order through FYERS."""

        fyers = self._client()
        normalized_side = side.upper()
        normalized_type = order_type.upper()
        payload = {
            "symbol": symbol,
            "qty": int(qty),
            "side": 1 if normalized_side == "BUY" else -1,
            "type": 2 if normalized_type == "MARKET" else 1,
            "productType": "INTRADAY",
            "validity": "DAY",
        }
        if normalized_type != "MARKET":
            if price is None:
                raise ValueError("price is required for LIMIT orders")
            payload["limitPrice"] = float(price)

        response = fyers.place_order(payload)
        if isinstance(response, dict) and response.get("s") not in {None, "ok", "OK"}:
            raise RuntimeError(response.get("message") or response.get("error") or str(response))
        return response if isinstance(response, dict) else {"raw": response}

    def subscribe_ticks(self, symbols: list[str], on_tick: Callable[[dict], None]) -> None:
        """Start the FYERS data websocket on a background thread."""

        if not broker_state.get("access_token"):
            raise RuntimeError("Cannot subscribe to ticks without a stored Fyers access token.")

        self._tick_callback = on_tick
        self._subscribed_symbols = symbols[:]
        socket_token = f"{self._client_id}:{self._access_token()}"

        def on_message(message):
            tick = self._normalize_tick(message)
            if tick and self._tick_callback:
                self._tick_callback(tick)

        def on_error(message):
            print("Fyers websocket error:", message)

        def on_close(message):
            print("Fyers websocket closed:", message)

        def on_open():
            # Fyers: SymbolUpdate websocket for live tick streaming.
            self._socket.subscribe(symbols=symbols, data_type="SymbolUpdate")
            keep_running = getattr(self._socket, "keep_running", None)
            if callable(keep_running):
                keep_running()

        self._socket = data_ws.FyersDataSocket(
            access_token=socket_token,
            log_path="",
            litemode=False,
            write_to_file=False,
            reconnect=True,
            on_connect=on_open,
            on_close=on_close,
            on_error=on_error,
            on_message=on_message,
        )

        self._socket_thread = threading.Thread(target=self._socket.connect, daemon=True)
        self._socket_thread.start()

    def unsubscribe(self) -> None:
        """Stop the live tick websocket if it is running."""

        if self._socket is None:
            return

        try:
            if self._subscribed_symbols:
                self._socket.unsubscribe(symbols=self._subscribed_symbols, data_type="SymbolUpdate")
        except Exception as exc:  # pragma: no cover - defensive shutdown path
            print("Fyers unsubscribe warning:", exc)

        for attr in ("disconnect", "close_connection", "close", "stop"):
            closer = getattr(self._socket, attr, None)
            if callable(closer):
                try:
                    closer()
                    break
                except Exception:
                    pass

        self._socket = None
        self._subscribed_symbols = []
        self._tick_callback = None
