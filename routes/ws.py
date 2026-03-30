"""WebSocket endpoint for streaming live ticks.

Future broker plug-in notes:
- Zerodha: bridge `KiteTicker` to the FastAPI websocket with the same async queue pattern.
- Upstox: bridge `MarketDataStreamer` callbacks into the FastAPI websocket.
- Angel One: bridge `SmartWebsocket` callbacks into the FastAPI websocket.
- Kotak: bridge the Kotak websocket callbacks into the FastAPI websocket.
- Dhan: bridge the Dhan websocket callbacks into the FastAPI websocket.
"""

from __future__ import annotations

import asyncio

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from brokers.fyers_adapter import FyersAdapter

router = APIRouter(tags=["ws"])


@router.websocket("/ws/ticks")
async def ticks_socket(websocket: WebSocket):
    """Stream normalized Fyers ticks to a browser websocket client."""

    await websocket.accept()
    symbols_param = websocket.query_params.get("symbols", "")
    symbols = [item.strip() for item in symbols_param.split(",") if item.strip()]
    if not symbols:
        await websocket.send_json({"error": "At least one symbol is required."})
        await websocket.close(code=1008)
        return

    adapter = FyersAdapter()
    loop = asyncio.get_running_loop()
    queue: asyncio.Queue[dict] = asyncio.Queue(maxsize=100)

    def enqueue_tick(tick: dict) -> None:
        try:
            queue.put_nowait(tick)
        except asyncio.QueueFull:
            # Drop the oldest pressure point for this POC rather than blocking the broker thread.
            pass

    try:
        adapter.subscribe_ticks(symbols, lambda tick: loop.call_soon_threadsafe(enqueue_tick, tick))
    except Exception as exc:
        await websocket.send_json({"error": str(exc)})
        await websocket.close(code=1011)
        return

    disconnect_task = asyncio.create_task(websocket.receive_text())
    try:
        while True:
            tick_task = asyncio.create_task(queue.get())
            done, pending = await asyncio.wait(
                {tick_task, disconnect_task},
                return_when=asyncio.FIRST_COMPLETED,
            )

            if disconnect_task in done:
                try:
                    await disconnect_task
                except WebSocketDisconnect:
                    pass
                for task in pending:
                    task.cancel()
                break

            tick = tick_task.result()
            await websocket.send_json(tick)
    except WebSocketDisconnect:
        pass
    finally:
        disconnect_task.cancel()
        adapter.unsubscribe()
