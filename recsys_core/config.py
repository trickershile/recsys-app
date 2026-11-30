"""Configuración centralizada del sistema (DevOps + ML).

Todos los módulos (API, worker y UI) leen exactamente los mismos valores.
Se pueden sobreescribir con variables de entorno sin tocar código.
"""

from __future__ import annotations

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_PATH = Path(os.getenv("MODEL_PATH", str(BASE_DIR / "model" / "model.pth")))
DATA_PATH = Path(os.getenv("DATA_PATH", str(BASE_DIR / "train.csv")))

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "127.0.0.1")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
QUEUE_NAME = os.getenv("QUEUE_NAME", "recsys_events")

API_URL = os.getenv("API_URL", "http://127.0.0.1:8014").rstrip("/")

# Estado del worker compartido por todos los workers de la API (HA).
WORKER_STATS_PATH = Path(os.getenv("WORKER_STATS_PATH", str(BASE_DIR / "model" / "worker_stats.json")))

INPUT_DIM = 5
HIDDEN_1 = 32
HIDDEN_2 = 16
DROPOUT = 0.2

FEATURE_NAMES = (
    "user_category_affinity",
    "past_views_product",
    "past_cart_adds",
    "product_popularity",
    "price_ratio_user_avg",
)

FEATURE_LABELS = (
    "Afinidad de categoría",
    "Vistas previas",
    "Agregados al carrito",
    "Popularidad",
    "Ratio precio/ticket",
)

DEFAULT_THRESHOLD = 0.5
DEFAULT_SEED = 42

OPTIMIZERS = ("Adam", "AdamW", "SGD", "RMSprop")
LOSSES = ("BCE", "MSE")
