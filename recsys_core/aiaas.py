"""Adaptador AIaaS opcional con contrato HTTP y *fallback* local.

La demo debe funcionar sin credenciales ni servicios externos. Por eso el
adaptador es **opt-in** (``AIAAS_ENABLED=1``) y siempre conserva una respuesta
determinista local si el proveedor no está configurado, tarda demasiado o falla.

Contrato esperado del proveedor
-------------------------------
``POST {AIAAS_BASE_URL}/v1/prescribe``

Request::

    {
      "user_id": "USR-1042",
      "product_id": "SKU-001",
      "purchase_probability": 0.71,
      "context": {"views": 2, "cart": 1, "affinity": 0.92}
    }

Response (mínimo)::

    {"action": "BUNDLE", "discount_pct": 5, "message": "..."}

Cualquier campo extra se conserva; los campos locales se usan como base para
que el dashboard nunca reciba una prescripción incompleta.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Any

import requests

from .prescriptive import ACTION_CATALOG

_lock = threading.Lock()
_stats: dict[str, Any] = {
    "calls": 0,
    "successes": 0,
    "fallbacks": 0,
    "last_error": None,
    "last_latency_ms": None,
    "last_call_at": None,
    "last_source": None,
    "last_reachable": None,
    "last_probe_at": None,
}


def settings() -> dict[str, Any]:
    """Lee la configuración en cada llamada para facilitar tests y despliegues."""
    enabled = os.getenv("AIAAS_ENABLED", "0").strip().lower() in {"1", "true", "yes", "on"}
    base_url = os.getenv("AIAAS_BASE_URL", "").strip().rstrip("/")
    return {
        "enabled": enabled,
        "base_url": base_url,
        "api_key": os.getenv("AIAAS_API_KEY", "").strip(),
        "timeout": float(os.getenv("AIAAS_TIMEOUT_SECONDS", "1.5")),
        "service_model": os.getenv("AIAAS_SERVICE_MODEL", "recsys-prescriptive-v1"),
    }


def is_configured() -> bool:
    cfg = settings()
    return bool(cfg["enabled"] and cfg["base_url"])


def _record(**updates: Any) -> None:
    with _lock:
        _stats.update(updates)


def _snapshot() -> dict[str, Any]:
    with _lock:
        return dict(_stats)


def status(probe: bool = False) -> dict[str, Any]:
    """Estado del adaptador. Con ``probe=True`` hace un GET /health acotado."""
    cfg = settings()
    configured = bool(cfg["enabled"] and cfg["base_url"])
    reachable = None
    error = None
    if probe and configured:
        try:
            started = time.perf_counter()
            response = requests.get(
                f"{cfg['base_url']}/health",
                headers=_headers(cfg),
                timeout=cfg["timeout"],
            )
            reachable = response.status_code < 500
            if response.status_code >= 400:
                error = f"HTTP {response.status_code}"
            latency = round((time.perf_counter() - started) * 1000, 2)
            _record(
                last_reachable=reachable,
                last_probe_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                last_latency_ms=latency,
                last_error=error,
            )
        except Exception as exc:  # pragma: no cover - depende del proveedor
            reachable = False
            error = str(exc)
            _record(
                last_reachable=False,
                last_probe_at=time.strftime("%Y-%m-%d %H:%M:%S"),
                last_error=error,
            )

    snap = _snapshot()
    if not configured:
        mode = "local-fallback"
        reason = "AIAAS_ENABLED=0 o AIAAS_BASE_URL vacío; se usa la política prescriptiva local."
    elif snap.get("last_reachable") is False:
        mode = "degraded-fallback"
        reason = "El proveedor no respondió; se mantiene la política local."
    else:
        mode = "aiaas"
        reason = "Adaptador configurado; el fallback local sigue disponible."
    return {
        "configured": configured,
        "enabled": cfg["enabled"],
        "base_url": cfg["base_url"] or None,
        "service_model": cfg["service_model"],
        "reachable": snap.get("last_reachable"),
        "mode": mode,
        "reason": reason,
        "timeout_seconds": cfg["timeout"],
        "last_probe_at": snap.get("last_probe_at"),
        "stats": {
            "calls": snap["calls"],
            "successes": snap["successes"],
            "fallbacks": snap["fallbacks"],
            "last_error": snap["last_error"],
            "last_latency_ms": snap["last_latency_ms"],
            "last_call_at": snap["last_call_at"],
            "last_source": snap["last_source"],
        },
    }


def _headers(cfg: dict[str, Any]) -> dict[str, str]:
    headers = {"Content-Type": "application/json", "X-AIaaS-Model": cfg["service_model"]}
    if cfg["api_key"]:
        headers["Authorization"] = f"Bearer {cfg['api_key']}"
    return headers


def _merge(local: dict[str, Any], remote: dict[str, Any], cfg: dict[str, Any]) -> dict[str, Any]:
    merged = dict(local)
    known = {"action", "action_label", "discount_pct", "expected_lift_pct", "message"}
    for key in known:
        if key in remote and remote[key] is not None:
            merged[key] = remote[key]
    action = str(merged.get("action", ""))
    if action not in ACTION_CATALOG:
        raise ValueError(f"acción remota no soportada: {action!r}")
    merged["action_label"] = ACTION_CATALOG[action]["label"]
    merged["source"] = "aiaas"
    merged["provider"] = remote.get("provider") or cfg["service_model"]
    for key, value in remote.items():
        merged.setdefault(key, value)
    return merged


def prescribe(
    user_id: str,
    product_id: str,
    purchase_probability: float,
    context: dict[str, Any],
    local: dict[str, Any],
) -> dict[str, Any]:
    """Intenta el proveedor AIaaS y cae al resultado local sin interrumpir la API."""
    cfg = settings()
    started = time.perf_counter()
    if not (cfg["enabled"] and cfg["base_url"]):
        _record(
            calls=_stats["calls"] + 1,
            fallbacks=_stats["fallbacks"] + 1,
            last_source="local-fallback",
            last_call_at=time.strftime("%Y-%m-%d %H:%M:%S"),
        )
        return {**local, "source": "local-fallback", "provider": "local"}

    payload = {
        "user_id": user_id,
        "product_id": product_id,
        "purchase_probability": round(float(purchase_probability), 6),
        "context": context,
    }
    try:
        response = requests.post(
            f"{cfg['base_url']}/v1/prescribe",
            json=payload,
            headers=_headers(cfg),
            timeout=cfg["timeout"],
        )
        response.raise_for_status()
        merged = _merge(local, response.json(), cfg)
        latency = round((time.perf_counter() - started) * 1000, 2)
        _record(
            calls=_stats["calls"] + 1,
            successes=_stats["successes"] + 1,
            last_source="aiaas",
            last_latency_ms=latency,
            last_call_at=time.strftime("%Y-%m-%d %H:%M:%S"),
            last_error=None,
            last_reachable=True,
        )
        return merged
    except Exception as exc:  # pragma: no cover - depende del proveedor
        latency = round((time.perf_counter() - started) * 1000, 2)
        _record(
            calls=_stats["calls"] + 1,
            fallbacks=_stats["fallbacks"] + 1,
            last_source="local-fallback",
            last_latency_ms=latency,
            last_call_at=time.strftime("%Y-%m-%d %H:%M:%S"),
            last_error=str(exc),
            last_reachable=False,
        )
        return {
            **local,
            "source": "local-fallback",
            "provider": "local",
            "fallback_reason": str(exc),
        }
