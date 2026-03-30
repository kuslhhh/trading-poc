"""Abstract broker adapter contract.

Future broker plug-in notes:
- Zerodha: use `kiteconnect.KiteConnect` for auth/data and `KiteTicker` for websockets.
- Upstox: use `upstox-python-sdk` with `HistoryApi` and `MarketDataStreamer`.
- Angel One: use `smartapi-python` with `SmartConnect` and `SmartWebsocket`.
- Kotak: plug in the Kotak Python SDK's historical and market-stream APIs here.
- Dhan: use the `dhanhq` SDK for REST data and its websocket stream.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable


class BrokerAdapter(ABC):
    """Standard broker interface used by the application routes."""

    @abstractmethod
    def get_auth_url(self) -> str:
        """Return the broker OAuth URL used to start login.

        Returns:
            str: A browser-openable URL that begins the broker authentication flow.
        """

    @abstractmethod
    def generate_access_token(self, auth_code: str) -> str:
        """Exchange an OAuth authorization code for an access token.

        Args:
            auth_code: The broker-provided authorization code returned after login.

        Returns:
            str: The access token string that can be reused for authenticated API calls.
        """

    @abstractmethod
    def get_profile(self) -> dict:
        """Fetch the authenticated broker profile.

        Returns:
            dict: A JSON-serializable dictionary with the broker account/profile payload.
        """

    @abstractmethod
    def get_historical_data(
        self, symbol: str, resolution: str, date_from: int, date_to: int
    ) -> list[dict]:
        """Return historical OHLCV candles for a symbol.

        Args:
            symbol: Broker symbol string such as `NSE:NIFTY50-INDEX`.
            resolution: Candle resolution, broker-specific but typically `1`, `5`, `15`, `60`, or `D`.
            date_from: Start time as a Unix timestamp in seconds.
            date_to: End time as a Unix timestamp in seconds.

        Returns:
            list[dict]: A list of normalized candles, each containing `t`, `o`, `h`, `l`, `c`, and `v`.
        """

    @abstractmethod
    def get_quotes(self, symbols: list[str]) -> list[dict]:
        """Return current quote snapshots for one or more symbols.

        Args:
            symbols: A list of broker symbols, e.g. `["NSE:SBIN-EQ", "NSE:NIFTY50-INDEX"]`.

        Returns:
            list[dict]: A list of JSON-serializable quote snapshots.
        """

    @abstractmethod
    def place_order(self, symbol: str, qty: int, side: str, order_type: str = "MARKET", price: float | None = None) -> dict:
        """Place a broker order.

        Args:
            symbol: Broker symbol string such as `NSE:SBIN-EQ`.
            qty: Quantity to buy or sell.
            side: Either `BUY` or `SELL`.
            order_type: Order type such as `MARKET` or `LIMIT`.
            price: Optional limit price for non-market orders.

        Returns:
            dict: Broker response payload, typically including order status and order id.
        """

    @abstractmethod
    def subscribe_ticks(self, symbols: list[str], on_tick: Callable[[dict], None]) -> None:
        """Start a live tick subscription and invoke a callback for each normalized tick.

        Args:
            symbols: A list of broker symbols to subscribe to.
            on_tick: A callback that receives normalized tick dictionaries with
                `symbol`, `ltp`, `volume`, and `timestamp`.

        Returns:
            None
        """

    @abstractmethod
    def unsubscribe(self) -> None:
        """Stop the active tick subscription.

        Returns:
            None
        """
