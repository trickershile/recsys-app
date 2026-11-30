"""Worker RabbitMQ: consume eventos y ejecuta inferencia PyTorch por evento.

Usa el MISMO modelo y la MISMA configuración que la API y la UI (recsys_core).
Incluye reconexión automática, ACK/NACK y apagado limpio por SIGINT/SIGTERM.
"""

from __future__ import annotations

import json
import logging
import os
import signal
import threading
import time

import pika
import requests
import torch

from recsys_core.config import API_URL, MODEL_PATH, QUEUE_NAME
from recsys_core.model import configure_runtime, load_model_hot
from recsys_core.queue import connection_parameters, declare_queue
from recsys_core.telemetry import write_worker_stats

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("recsys.worker")
logging.getLogger("pika").setLevel(logging.WARNING)  # evita ruido AMQP en consola

configure_runtime()
_stop = threading.Event()
_processed = 0
WORKER_ID = f"{os.getpid()}@{os.uname().nodename if hasattr(os, 'uname') else os.getenv('COMPUTERNAME', 'local')}"


def _shutdown(signum: int, _frame: object) -> None:
    log.info("Señal %s recibida: cerrando consumidor...", signum)
    _stop.set()


def process_event(
    ch: pika.adapters.blocking_connection.BlockingChannel,
    method: pika.spec.Basic.Deliver,
    _properties: pika.spec.BasicProperties,
    body: bytes,
) -> None:
    global _processed
    try:
        event = json.loads(body.decode("utf-8"))
        features = event["features"]
        if len(features) != 5:
            raise ValueError(f"Se esperaban 5 features, llegaron {len(features)}")

        started = time.perf_counter()
        model = load_model_hot(str(MODEL_PATH))  # ve pesos reentrenados en caliente
        with torch.inference_mode():
            prob = float(
                model(torch.as_tensor([features], dtype=torch.float32))
                .squeeze()
                .item()
            )
        latency = (time.perf_counter() - started) * 1000
        _processed += 1

        log.info(
            "%s | user=%s prod=%s | P(compra)=%.4f | %.2f ms | total=%d",
            event.get("event_type", "?"),
            event.get("user_id", "?"),
            event.get("product_id", "?"),
            prob,
            latency,
            _processed,
        )
        # Heartbeat best-effort: permite a /verify/hybrid confirmar el camino async.
        stats = {
            "events_processed": _processed,
            "last_probability": prob,
            "last_latency_ms": round(latency, 3),
            "last_event_id": event.get("event_id"),
            "last_event_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "worker_id": WORKER_ID,
        }
        write_worker_stats(stats)  # compartido por todos los workers de la API
        try:
            requests.post(f"{API_URL}/worker/stats", json=stats, timeout=0.3)
        except Exception:
            pass  # el worker nunca se bloquea por el panel de observabilidad
        ch.basic_ack(delivery_tag=method.delivery_tag)
    except Exception as exc:
        log.error("Error procesando evento: %s", exc)
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)


def main() -> None:
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)
    log.info("Modelo listo (%s) | columna '%s'", MODEL_PATH, QUEUE_NAME)

    while not _stop.is_set():
        connection: pika.BlockingConnection | None = None
        try:
            connection = pika.BlockingConnection(connection_parameters())
            channel = connection.channel()
            declare_queue(channel)
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue=QUEUE_NAME, on_message_callback=process_event)
            log.info("Escuchando '%s' en %s:%s", QUEUE_NAME, connection_parameters().host, connection_parameters().port)

            while not _stop.is_set():
                connection.process_data_events(time_limit=1.0)
        except Exception as exc:  # pragma: no cover - depende de RabbitMQ
            if not _stop.is_set():
                log.warning("Broker no disponible (%s). Reintentando en 3s...", exc)
                _stop.wait(3)
        finally:
            if connection and connection.is_open:
                connection.close()
    log.info("Worker detenido. Eventos procesados: %d", _processed)


if __name__ == "__main__":
    main()
