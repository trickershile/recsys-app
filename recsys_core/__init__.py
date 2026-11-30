"""Núcleo compartido del recommender (API, worker y Streamlit)."""

from .config import FEATURE_LABELS, FEATURE_NAMES, INPUT_DIM, MODEL_PATH, QUEUE_NAME
from .data import CATALOGO, PERFILES, build_candidates, explain_reason
from .model import HybridRecommenderNet, load_model, predict_batch
from .queue import RabbitMQClient

__all__ = [
    "CATALOGO",
    "FEATURE_LABELS",
    "FEATURE_NAMES",
    "INPUT_DIM",
    "MODEL_PATH",
    "PERFILES",
    "QUEUE_NAME",
    "HybridRecommenderNet",
    "RabbitMQClient",
    "build_candidates",
    "explain_reason",
    "load_model",
    "predict_batch",
]
