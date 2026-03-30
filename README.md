# Broker Integration POC

Minimal FastAPI proof of concept for broker integration using the adapter pattern.

## FYERS v3 API Reference

Auth:

```text
GET    /api/v3/generate-authcode
POST   /api/v3/generate-token
POST   /api/v3/validate-authcode
```

Orders:

```text
GET     /api/v3/orders
POST    /api/v3/orders
PUT     /api/v3/orders
DELETE  /api/v3/orders

GET     /api/v3/orders/sync

POST    /api/v3/multi-order
POST    /api/v3/multi-leg-order
```

Positions:

```text
GET     /api/v3/positions
DELETE  /api/v3/positions
```

Funds:

```text
GET   /api/v3/funds
```

Holdings:

```text
GET   /api/v3/holdings
```

Trade:

```text
GET   /api/v3/trades
```

Market Data:

```text
GET   /api/v3/quotes
GET   /api/v3/depth
GET   /api/v3/history
GET   /api/v3/market-status
```

Margin:

```text
POST   /api/v3/span-margin
```

Socket:

```text
wss://api.fyers.in/socket/v3/data
wss://api.fyers.in/socket/v3/order
```

## What it does

- Fyers OAuth login and callback flow
- Historical OHLCV data endpoint
- Live tick streaming over WebSocket
- Buy and sell order endpoints
- Frontend page with auth, live ticks, historical candles, and order placement

## Structure

- `main.py` - FastAPI app entry point
- `config.py` - environment loading and validation
- `state.py` - in-memory broker state
- `brokers/base.py` - abstract broker adapter contract
- `brokers/fyers_adapter.py` - FYERS implementation
- `routes/auth.py` - auth and token status routes
- `routes/data.py` - history and quote routes
- `routes/order.py` - buy and sell routes
- `routes/ws.py` - live tick websocket
- `static/index.html` - minimal UI

## Setup

1. Copy `.env.example` to `.env`.
2. Fill in your FYERS credentials.
3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Start the server:

```bash
uvicorn main:app --reload
```

5. Open:

```text
http://localhost:8000
```

## Environment Variables

Required:

- `FYERS_APP_ID`
- `FYERS_SECRET_KEY`
- `FYERS_REDIRECT_URI`

Example:

```env
FYERS_APP_ID=your_app_id_here
FYERS_SECRET_KEY=your_secret_key_here
FYERS_REDIRECT_URI=http://localhost:8000/auth/fyers/callback
```

## Routes

### Auth

- `GET /auth/fyers`
- `GET /auth/fyers/callback`
- `GET /callback`
- `GET /auth/status`
- `POST /auth/refresh`

### Data

- `GET /api/history?symbol=...&resolution=...&from=YYYY-MM-DD&to=YYYY-MM-DD`
- `GET /api/quotes?symbols=...`

### Orders

- `POST /api/order/buy`
- `POST /api/order/sell`

### WebSocket

- `WS /ws/ticks?symbols=...`

## Notes

- The current implementation stores access and refresh tokens in memory for POC purposes.
- The adapter pattern is ready for adding Zerodha, Upstox, Angel One, Kotak, and Dhan later.
- The FYERS websocket bridge runs in a background thread and forwards normalized ticks into the FastAPI websocket handler.

## Broker Extension Path

To add another broker:

1. Implement a new adapter under `brokers/`.
2. Keep the same `BrokerAdapter` interface.
3. Wire the new adapter into the routes or a broker factory.
4. Add broker-specific auth/data/order mapping inside the adapter only.
