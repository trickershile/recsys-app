"""Estado del worker compartido entre procesos mediante un archivo JSON atómico.

Los workers de uvicorn tienen memoria separada: un heartbeat recibido por el
proceso A no es visible para el proceso B. Compartir este archivo (montado como
volumen en Docker) mantiene `/verify/hybrid` y `/health` consistentes.

Cada consumidor mantiene su propio contador de eventos. El archivo guarda una
entrada por `worker_id` y expone el **total agregado** para que varios
consumidores no se pisen el contador al escribir (antes el último en escribir
imponía su valor local y el total podía retroceder).
"""

from __future__ import annotations

import json
import os
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from .config import WORKER_STATS_PATH

MAX_AGE_SECONDS = 300
MAX_WORKERS_KEEP = 16

EMPTY_STATS: dict[str, Any] = {
    "events_processed": 0,
    "worker_count": 0,
    "last_probability": None,
    "last_latency_ms": None,
    "last_event_at": None,
    "last_event_id": None,
    "updated_at": 0.0,
    "worker_id": None,
}

_LATEST_FIELDS = (
    "last_probability",
    "last_latency_ms",
    "last_event_at",
    "last_event_id",
    "worker_id",
    "updated_at",
)
_thread_lock = threading.Lock()


def _read_raw() -> dict[str, Any]:
    try:
        data = json.loads(Path(WORKER_STATS_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@contextmanager
def _process_lock() -> Iterator[None]:
    """Bloqueo entre procesos para que el read-modify-write no pierda entradas."""
    lock_path = Path(str(WORKER_STATS_PATH) + ".lock")
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = os.open(lock_path, os.O_CREAT | os.O_RDWR)
    try:
        if os.name == "nt":  # pragma: no cover - depende del SO
            import msvcrt

            msvcrt.locking(handle, msvcrt.LK_LOCK, 1)
        else:  # pragma: no cover - depende del SO
            import fcntl

            fcntl.flock(handle, fcntl.LOCK_EX)
        yield
    finally:
        try:
            if os.name == "nt":  # pragma: no cover - depende del SO
                import msvcrt

                msvcrt.locking(handle, msvcrt.LK_UNLCK, 1)
            else:  # pragma: no cover - depende del SO
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_UN)
        finally:
            os.close(handle)


def _aggregate(workers: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Suma los contadores por worker y toma los últimos campos de actividad."""
    total = 0
    latest: dict[str, Any] | None = None
    for entry in workers.values():
        try:
            total += int(entry.get("events_processed") or 0)
        except (TypeError, ValueError):
            continue
        if latest is None or float(entry.get("updated_at") or 0) >= float(
            latest.get("updated_at") or 0
        ):
            latest = entry
    payload = dict(EMPTY_STATS)
    payload["events_processed"] = total
    payload["worker_count"] = len(workers)
    if latest:
        for field in _LATEST_FIELDS:
            payload[field] = latest.get(field)
    return payload


def _normalize_workers(raw: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Migra el formato plano antiguo a entradas por worker."""
    workers = raw.get("workers")
    if isinstance(workers, dict) and workers:
        return {
            str(worker_id): dict(entry)
            for worker_id, entry in workers.items()
            if isinstance(entry, dict)
        }
    if "events_processed" in raw:
        legacy_id = str(raw.get("worker_id") or "legacy")
        return {
            legacy_id: {
                key: raw.get(key) for key in EMPTY_STATS if key in raw
            }
        }
    return {}


def write_worker_stats(stats: dict[str, Any]) -> None:
    target = Path(WORKER_STATS_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    worker_id = str(stats.get("worker_id") or f"pid-{os.getpid()}")
    # Archivo temporal único por proceso/hilo: evita que dos workers colisionen.
    tmp = target.with_name(f".{target.name}.{os.getpid()}.{id(stats):x}.tmp")

    with _thread_lock, _process_lock():
        workers = _normalize_workers(_read_raw())
        previous = workers.get(worker_id, {})
        entry = {
            **EMPTY_STATS,
            **previous,
            **stats,
            "worker_id": worker_id,
            "updated_at": time.time(),
        }
        # El contador de cada worker solo crece, aunque el proceso se reinicie.
        entry["events_processed"] = max(
            int(previous.get("events_processed") or 0),
            int(stats.get("events_processed") or 0),
        )
        workers[worker_id] = entry
        if len(workers) > MAX_WORKERS_KEEP:
            kept = sorted(
                workers.items(),
                key=lambda item: float(item[1].get("updated_at") or 0),
                reverse=True,
            )[:MAX_WORKERS_KEEP]
            workers = dict(kept)
        payload = _aggregate(workers)
        payload["workers"] = workers
        tmp.write_text(json.dumps(payload), encoding="utf-8")
        # En Windows, os.replace puede fallar si otro proceso está leyendo el
        # destino justo en ese instante; reintentamos brevemente.
        for attempt in range(8):
            try:
                os.replace(tmp, target)
                return
            except PermissionError:
                if attempt == 7:
                    tmp.unlink(missing_ok=True)
                    raise
                time.sleep(0.02 * (attempt + 1))


def read_worker_stats() -> dict[str, Any]:
    raw = _read_raw()
    if not raw:
        return dict(EMPTY_STATS)
    workers = _normalize_workers(raw)
    if workers:
        aggregated = _aggregate(workers)
    else:
        aggregated = {
            **EMPTY_STATS,
            **{k: v for k, v in raw.items() if k in EMPTY_STATS},
        }
    fresh = time.time() - float(aggregated.get("updated_at") or 0) <= MAX_AGE_SECONDS
    return aggregated if fresh else dict(EMPTY_STATS)
