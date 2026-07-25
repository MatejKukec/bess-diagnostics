"""Manual check: `python scripts/ws_smoke_test.py` while the simulator is running."""

import asyncio
import contextlib

import websockets


async def main() -> None:
    async with websockets.connect("ws://127.0.0.1:8080/ws/live") as ws:
        for _ in range(3):
            print(await ws.recv())


with contextlib.suppress(KeyboardInterrupt):
    asyncio.run(main())
