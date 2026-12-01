"""Smoke test opcional contra una API en marcha.

Uso: API_URL=http://127.0.0.1:8014 python tests/smoke_api.py
"""

from __future__ import annotations

import os
import sys

import requests

def pick_base() -> str:
    candidates = [
        os.getenv("API_URL", "").rstrip("/"),
        "http://127.0.0.1:8014",
        "http://localhost:8000",
    ]
    for base in filter(None, candidates):
        try:
            if requests.get(f"{base}/health", timeout=2).status_code == 200:
                return base
        except Exception:
            continue
    raise SystemExit("No hay API disponible en :8014 ni :8000. Arranca la API antes de ejecutar smoke_api.py.")


def main() -> int:
    try:
        base = pick_base()
        print("[info] API:", base)
        health = requests.get(f"{base}/health", timeout=3).json()
        assert health["status"] == "ok", health
        print("[ok] /health ->", health["model_fingerprint"])

        info = requests.get(f"{base}/model/info", timeout=3).json()
        assert len(info["weights"]["layers"]) == 3
        print("[ok] /model/info ->", info["weights"]["total_params"], "parámetros")

        payload = {
            "user_id": "USR-1042",
            "threshold": 0.5,
            "candidates": [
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
                    "price_ratio_user_avg": 0.62,
                },
            ],
        }
        rec = requests.post(f"{base}/recommend", json=payload, timeout=5).json()
        assert len(rec["recommendations"]) == 2
        assert rec["recommendations"][0]["purchase_probability"] >= rec["recommendations"][1]["purchase_probability"]
        print("[ok] /recommend ->", rec["inference_ms"], "ms", "fp", rec["model_fingerprint"])

        train = requests.post(
            f"{base}/model/train",
            json={
                "epochs": 5,
                "learning_rate": 0.01,
                "optimizer": "Adam",
                "loss": "BCE",
                "batch_size": 32,
                "apply_weights": False,
                "persist": False,
            },
            timeout=30,
        ).json()
        assert train["status"] == "trained"
        assert len(train["history"]) == 5
        print("[ok] /model/train ->", train["final"], "delta", train["weight_delta"])

        reset = requests.post(f"{base}/model/reset", json={}, timeout=10).json()
        assert reset["fingerprint"] == health["model_fingerprint"]
        print("[ok] /model/reset ->", reset["fingerprint"])

        print("[info] /events y /queue/stats requieren RabbitMQ en marcha")
        return 0
    except Exception as exc:
        print("[fail]", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
