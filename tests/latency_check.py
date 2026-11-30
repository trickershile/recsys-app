"""Prueba de carga + verificación del sistema híbrido.

Uso: python tests/latency_check.py
Objetivo: p95 < 200 ms en POST /recommend y pipeline API→RabbitMQ→worker operativo.
"""

from __future__ import annotations

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

CANDIDATES = [
    {
        "product_id": "SKU-001",
        "user_category_affinity": 0.92,
        "past_views_product": 2,
        "past_cart_adds": 1,
        "product_popularity": 0.86,
        "price_ratio_user_avg": 1.06,
    },
    {
        "product_id": "SKU-003",
        "user_category_affinity": 0.68,
        "past_views_product": 0,
        "past_cart_adds": 0,
        "product_popularity": 0.91,
        "price_ratio_user_avg": 0.53,
    },
]
PAYLOAD = {"user_id": "USR-1042", "candidates": CANDIDATES, "threshold": 0.5}


def pick_base() -> str:
    candidates = [os.getenv("API_URL", "").rstrip("/"), "http://127.0.0.1:8014", "http://localhost:8000"]
    for base in filter(None, candidates):
        try:
            requests.get(f"{base}/health", timeout=2)
            return base
        except Exception:
            continue
    raise SystemExit("No hay API en marcha. Arranca api.py antes de ejecutar esta prueba.")


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(int(q * (len(ordered) - 1)), len(ordered) - 1)]


def main() -> int:
    base = pick_base()
    session = requests.Session()
    print(f"API: {base}")

    # 1) Camino async: publicar evento y esperar a que el worker reporte inferencia.
    event = {
        "user_id": "USR-1042",
        "product_id": "SKU-001",
        "event_type": "view",
        "event_id": f"latency-check-{int(time.time())}",
        "features": [CANDIDATES[0][name] for name in (
            "user_category_affinity", "past_views_product", "past_cart_adds",
            "product_popularity", "price_ratio_user_avg",
        )],
    }
    published = session.post(f"{base}/events", json=event, timeout=3)
    print("evento publicado:", published.status_code, published.json().get("status"))
    for _ in range(30):
        verify = session.get(f"{base}/verify/hybrid", timeout=3).json()
        if verify.get("checks", {}).get("worker_ejecuto_inferencia"):
            break
        time.sleep(0.2)

    # 2) Calentamiento y carga concurrente.
    for _ in range(20):
        session.post(f"{base}/recommend", json=PAYLOAD, timeout=3)

    def one_call(_: int) -> tuple[float, int]:
        started = time.perf_counter()
        try:
            response = session.post(f"{base}/recommend", json=PAYLOAD, timeout=3)
            return (time.perf_counter() - started) * 1000, response.status_code
        except Exception:
            return 3000.0, 0

    total_requests = 300
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(one_call, range(total_requests)))
    wall = time.perf_counter() - started

    latencies = [ms for ms, _ in results]
    errors = sum(1 for _, status in results if status != 200)
    p50, p95, p99 = percentile(latencies, 0.5), percentile(latencies, 0.95), percentile(latencies, 0.99)

    print(f"peticiones: {total_requests} | errores: {errors} | RPS: {total_requests / wall:.1f}")
    print(f"p50={p50:.2f} ms | p95={p95:.2f} ms | p99={p99:.2f} ms | max={max(latencies):.2f} ms")
    print("metrics servidor:", session.get(f"{base}/metrics", timeout=3).json())

    print("verificación híbrida:", verify.get("hybrid_ok"), verify.get("checks"))
    ok = errors == 0 and p95 < 200 and verify.get("hybrid_ok", False)
    print("RESULTADO:", "OK" if ok else "FUERA DE SLO")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
