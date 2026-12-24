import asyncio
import json

import websockets

from ivs_engine.packet import BoxPacket
from ivs_engine.publish import put_latest, publish


def test_put_latest_drops_oldest():
    async def run():
        queue = asyncio.Queue(maxsize=30)
        for i in range(40):
            put_latest(queue, BoxPacket("a", i, 0, (), "sample"))
        return [queue.get_nowait().t_ms for _ in range(queue.qsize())]

    assert asyncio.run(run()) == list(range(10, 40))


def test_publish_reconnects_after_server_closes():
    async def run():
        connections = asyncio.Queue()

        async def server(ws):
            assert ws.request_headers["Authorization"] == "Bearer rahasia"
            connections.put_nowait(json.loads(await ws.recv())["camera"])
            await ws.close()

        async def feed(queue):
            for i in range(1000):
                put_latest(queue, BoxPacket("a", i, 0, (), "sample"))
                await asyncio.sleep(0.05)

        async with websockets.serve(server, "127.0.0.1", 0) as srv:
            port = srv.sockets[0].getsockname()[1]
            queue = asyncio.Queue(maxsize=30)
            tasks = [
                asyncio.create_task(publish(queue, f"ws://127.0.0.1:{port}", "rahasia")),
                asyncio.create_task(feed(queue)),
            ]
            try:
                return [await asyncio.wait_for(connections.get(), 5) for _ in range(2)]
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)

    assert asyncio.run(run()) == ["a", "a"]
