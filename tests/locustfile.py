"""Prueba de carga con Locust para el RecSys Híbrido (FastAPI).

Uso:
    # Contra API local (:8014)
    locust -f tests/locustfile.py --headless -u 20 -r 5 --run-time 30s --host http://127.0.0.1:8014
    # Contra Docker Compose (:8000)
    locust -f tests/locustfile.py --headless -u 20 -r 5 --run-time 30s --host http://localhost:8000
"""

import random
import time
from locust import HttpUser, task, between

SAMPLE_CANDIDATES = [
    {
        "product_id": "SKU-001",
        "user_category_affinity": 0.92,
        "past_views_product": 2,
        "past_cart_adds": 1,
        "product_popularity": 0.86,
        "price_ratio_user_avg": 1.06,
    },
    {
        "product_id": "SKU-002",
        "user_category_affinity": 0.65,
        "past_views_product": 1,
        "past_cart_adds": 0,
        "product_popularity": 0.72,
        "price_ratio_user_avg": 0.95,
    },
    {
        "product_id": "SKU-006",
        "user_category_affinity": 0.74,
        "past_views_product": 1,
        "past_cart_adds": 0,
        "product_popularity": 0.55,
        "price_ratio_user_avg": 2.16,
    },
]

class RecSysUser(HttpUser):
    wait_time = between(0.05, 0.2)

    @task(5)
    def test_recommendation_v1(self):
        """Prueba endpoint síncrono crítico /v1/recommend (SLO: p95 < 200ms)."""
        payload = {
            "user_id": f"USR-{random.randint(1000, 9999)}",
            "candidates": SAMPLE_CANDIDATES,
            "threshold": 0.5,
        }
        with self.client.post("/v1/recommend", json=payload, catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Status code: {resp.status_code}")

    @task(3)
    def test_prescriptive_v1(self):
        """Prueba endpoint de prescripción empresarial /v1/prescribe."""
        payload = {
            "user_id": f"USR-{random.randint(1000, 9999)}",
            "candidates": SAMPLE_CANDIDATES,
            "threshold": 0.5,
            "include_aiaas": False,
        }
        with self.client.post("/v1/prescribe", json=payload, catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Status code: {resp.status_code}")

    @task(2)
    def test_async_event(self):
        """Prueba publicación de eventos al broker RabbitMQ /v1/events."""
        payload = {
            "event_id": f"locust-{random.randint(100000, 999999)}",
            "timestamp": time.time(),
            "user_id": "USR-1042",
            "product_id": "SKU-001",
            "event_type": random.choice(["view", "cart_add"]),
            "features": [0.92, 2.0, 1.0, 0.86, 1.06],
        }
        with self.client.post("/v1/events", json=payload, catch_response=True) as resp:
            if resp.status_code == 200:
                resp.success()
            else:
                resp.failure(f"Status code: {resp.status_code}")

    @task(1)
    def test_health_check(self):
        """Monitoreo de salud y métricas de servidor."""
        self.client.get("/health")
        self.client.get("/metrics")
