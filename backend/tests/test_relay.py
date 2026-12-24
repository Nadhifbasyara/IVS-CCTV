import asyncio

from app.relay import Relay


async def _drain(queue):
    return [queue.get_nowait() for _ in range(queue.qsize())]


def test_slow_viewer_drops_oldest():
    async def run():
        relay = Relay()
        queue = relay.subscribe("a")
        for i in range(1, 41):
            relay.publish("a", str(i))
        return await _drain(queue)

    assert asyncio.run(run()) == [str(i) for i in range(11, 41)]


def test_unsubscribed_viewer_gets_nothing():
    async def run():
        relay = Relay()
        queue = relay.subscribe("a")
        relay.unsubscribe("a", queue)
        relay.publish("a", "x")
        return queue.empty()

    assert asyncio.run(run())
