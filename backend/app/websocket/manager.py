"""WebSocket hub with topic subscription. `publish` is safe to call from any thread."""
import asyncio

from fastapi import WebSocket

TOPICS = {"alerts", "telemetry", "detections", "incidents", "cameras"}


class Client:
    def __init__(self, ws: WebSocket, role: str) -> None:
        self.ws, self.role = ws, role
        self.topics = set(TOPICS)
        self.queue: asyncio.Queue = asyncio.Queue(maxsize=200)


class Hub:
    def __init__(self) -> None:
        self.clients: set[Client] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    def publish(self, topic: str, event: str, data: dict, viewer_ok: bool = True) -> None:
        if self.loop is None or self.loop.is_closed():
            return
        message = {"topic": topic, "event": event, "data": data}
        self.loop.call_soon_threadsafe(self._enqueue, message, viewer_ok)

    def _enqueue(self, message: dict, viewer_ok: bool) -> None:
        for client in list(self.clients):
            if message["topic"] not in client.topics or (client.role == "VIEWER" and not viewer_ok):
                continue
            if client.queue.full():  # slow client: drop the oldest message
                client.queue.get_nowait()
            client.queue.put_nowait(message)


hub = Hub()
