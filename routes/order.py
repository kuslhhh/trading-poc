"""Order endpoints for FYERS buy/sell placement.

Future broker plug-in notes:
- Zerodha: map to `KiteConnect.place_order()`.
- Upstox: map to the Upstox order placement API.
- Angel One: map to `SmartConnect.placeOrder()`.
- Kotak: map to the Kotak order entry SDK method.
- Dhan: map to the `dhanhq` order placement method.
"""

from __future__ import annotations

from pydantic import BaseModel, Field
from fastapi import APIRouter, HTTPException

from brokers.fyers_adapter import FyersAdapter

router = APIRouter(prefix="/api/order", tags=["order"])
adapter = FyersAdapter()


class OrderRequest(BaseModel):
    """Minimal order payload for the POC."""

    symbol: str = Field(..., examples=["NSE:SBIN-EQ"])
    qty: int = Field(..., gt=0)
    order_type: str = Field(default="MARKET", examples=["MARKET", "LIMIT"])
    price: float | None = Field(default=None)


def _place(side: str, payload: OrderRequest):
    try:
        return adapter.place_order(
            symbol=payload.symbol,
            qty=payload.qty,
            side=side,
            order_type=payload.order_type,
            price=payload.price,
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/buy")
def buy_order(payload: OrderRequest):
    """Place a BUY order."""

    return _place("BUY", payload)


@router.post("/sell")
def sell_order(payload: OrderRequest):
    """Place a SELL order."""

    return _place("SELL", payload)
