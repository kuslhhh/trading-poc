"""Historical and quote REST endpoints.

Future broker plug-in notes:
- Zerodha: map these routes to `kite.historical_data()` and `kite.quote()`.
- Upstox: map to `HistoryApi` and quote endpoints in the Upstox SDK.
- Angel One: map to SmartAPI historical and quote methods.
- Kotak: map to the Kotak SDK equivalents for historical and quote data.
- Dhan: map to the Dhan historical/quote REST methods.
"""

from __future__ import annotations

from datetime import datetime, time, timezone

from fastapi import APIRouter, HTTPException, Query

from brokers.fyers_adapter import FyersAdapter

router = APIRouter(prefix="/api", tags=["data"])
adapter = FyersAdapter()


def _parse_date(value: str, end_of_day: bool = False) -> int:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid date format: {value}. Use YYYY-MM-DD.") from exc

    if end_of_day:
        parsed = datetime.combine(parsed.date(), time.max)
    else:
        parsed = datetime.combine(parsed.date(), time.min)

    return int(parsed.replace(tzinfo=timezone.utc).timestamp())


@router.get("/history")
def history(
    symbol: str = Query(..., description="Broker symbol such as NSE:NIFTY50-INDEX"),
    resolution: str = Query(..., description="Candle resolution like 1, 5, 15, 60, or 1D"),
    from_date: str = Query(..., alias="from", description="Start date in YYYY-MM-DD"),
    to_date: str = Query(..., alias="to", description="End date in YYYY-MM-DD"),
):
    """Return normalized OHLCV candles for the requested symbol and date range."""

    if not symbol.strip():
        raise HTTPException(status_code=400, detail="Symbol cannot be empty.")

    try:
        candles = adapter.get_historical_data(
            symbol=symbol,
            resolution=resolution,
            date_from=_parse_date(from_date, end_of_day=False),
            date_to=_parse_date(to_date, end_of_day=True),
        )
        return candles
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"History request failed: {exc}") from exc


@router.get("/quotes")
def quotes(symbols: str = Query(..., description="Comma-separated broker symbols")):
    """Return normalized quote snapshots for the requested symbols."""

    symbol_list = [item.strip() for item in symbols.split(",") if item.strip()]
    if not symbol_list:
        raise HTTPException(status_code=400, detail="At least one symbol is required.")

    try:
        return adapter.get_quotes(symbol_list)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Quote request failed: {exc}") from exc
