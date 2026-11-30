"""Cliente RabbitMQ con conexión persistente y reconexión automática.

ANTES: cada evento abría y cerraba una conexión TCP + handshake AMQP (caro y
fragil). AHORA: una conexión reutilizable protegida por lock, con reintento y
cierre limpio.
"""

from __future__ import annotations

import json
import threading
import time
from typing import Any

import pika

from .config import QUEUE_NAME, RABBITMQ_HOST, RABBITMQ_PORT


def connection_parameters() -> pika.ConnectionParameters:
    return pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        connection_attempts=1,
        retry_delay=1,
        socket_timeout=2,
        blocked_connection_timeout=5,
    )


def declare_queue(channel: pika.adapters.blocking_connection.BlockingChannel, passive: bool = False):
    """Declara (o consulta, si passive) la cola y devuelve la respuesta AMQP."""
    return channel.queue_declare(queue=QUEUE_NAME, durable=True, passive=passive)


class RabbitMQClient:
    """Publicador persistente + consulta de estadísticas de la cola."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._connection: pika.BlockingConnection | None = None
        self._channel: pika.adapters.blocking_connection.BlockingChannel | None = None

    @property
    def connected(self) -> bool:
        with self._lock:
            return bool(self._connection and self._connection.is_open)

    def _connect(self) -> None:
        self._connection = pika.BlockingConnection(connection_parameters())
        self._channel = self._connection.channel()
        declare_queue(self._channel)

    def _reset(self) -> None:
        try:
            if self._connection and self._connection.is_open:
                self._connection.close()
        except Exception:
            pass
        self._connection = None
        self._channel = None

    def publish(self, payload: dict[str, Any], retries: int = 2) -> dict[str, Any]:
        last_error: Exception | None = None
        with self._lock:
            for attempt in range(retries + 1):
                try:
                    if not (self._connection and self._connection.is_open):
                        self._connect()
                    assert self._channel is not None
                    self._channel.basic_publish(
                        exchange="",
                        routing_key=QUEUE_NAME,
                        body=json.dumps(payload, ensure_ascii=False),
                        properties=pika.BasicProperties(
                            delivery_mode=2,
                            content_type="application/json",
                            timestamp=int(time.time()),
                        ),
                    )
                    return {
                        "status": "queued",
                        "queue": QUEUE_NAME,
                        "attempt": attempt + 1,
                        "event_id": payload.get("event_id"),
                    }
                except Exception as exc:  # pragma: no cover - depende de RabbitMQ
                    last_error = exc
                    self._reset()
        return {
            "status": "error",
            "queue": QUEUE_NAME,
            "error": str(last_error) if last_error else "unknown",
        }

    def stats(self) -> dict[str, Any]:
        """Consulta no destructiva: número de mensajes y consumidores."""
        with self._lock:
            try:
                if not (self._connection and self._connection.is_open):
                    self._connect()
                assert self._channel is not None
                result = declare_queue(self._channel, passive=True)
                return {
                    "available": True,
                    "queue": QUEUE_NAME,
                    "messages": int(result.method.message_count),
                    "consumers": int(result.method.consumer_count),
                }
            except Exception as exc:  # pragma: no cover - depende de RabbitMQ
                self._reset()
                return {
                    "available": False,
                    "queue": QUEUE_NAME,
                    "messages": 0,
                    "consumers": 0,
                    "error": str(exc),
                }

    def close(self) -> None:
        with self._lock:
            self._reset()
