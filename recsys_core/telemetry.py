"""Estado del worker compartido entre procesos mediante un archivo JSON atómico.

Los workers de uvicorn tienen memoria separada: un heartbeat recibido por el
proceso A no es visible para el proceso B. Compartir este archivo (montado como
volumen en Docker) mantiene `/verify/hybrid` y `/health` consistentes.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path
from typing import Any

from .config import WORKER_STATS_PATH

MAX_AGE_SECONDS = 300

EMPTY_STATS: dict[str, Any] = {
    "events_processed": 0,
    "last_probability": None,
    "last_latency_ms": None,
    "last_event_at": None,
    "last_event_id": None,
    "updated_at": 0.0,
    "worker_id": None,
}


def write_worker_stats(stats: dict[str, Any]) -> None:
    target = Path(WORKER_STATS_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    payload = {**EMPTY_STATS, **stats, "updated_at": time.time()}
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, target)


def read_worker_stats() -> dict[str, Any]:
    try:
        data = json.loads(Path(WORKER_STATS_PATH).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(EMPTY_STATS)
    if not isinstance(data, dict):
        return dict(EMPTY_STATS)
    fresh = time.time() - float(data.get("updated_at", 0)) <= MAX_AGE_SECONDS
    return {**EMPTY_STATS, **{k: v for k, v in data.items() if k in EMPTY_STATS}} if fresh else dict(EMPTY_STATS)
