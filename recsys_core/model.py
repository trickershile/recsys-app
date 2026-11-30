"""Definición única de la red neuronal y utilidades de inferencia.

ANTES: esta clase estaba copiada en api.py, worker.py y app.py (tres copias que
podían divergir). AHORA: una sola fuente de verdad para pesos, arquitectura y
cálculo de importancias.
"""

from __future__ import annotations

import hashlib
import threading
import time
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn as nn

from .config import (
    DROPOUT,
    FEATURE_LABELS,
    FEATURE_NAMES,
    HIDDEN_1,
    HIDDEN_2,
    INPUT_DIM,
    MODEL_PATH,
)


class HybridRecommenderNet(nn.Module):
    """MLP binario: 5 features -> 32 -> 16 -> 1 + Sigmoid."""

    def __init__(self, input_dim: int = INPUT_DIM) -> None:
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(input_dim, HIDDEN_1),
            nn.ReLU(),
            nn.Dropout(DROPOUT),
            nn.Linear(HIDDEN_1, HIDDEN_2),
            nn.ReLU(),
            nn.Linear(HIDDEN_2, 1),
            nn.Sigmoid(),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


_runtime_lock = threading.Lock()
_runtime_ready = False


def configure_runtime() -> None:
    """Evita oversubscripción de hilos: el batch es tiny, 1 hilo da menor p99."""
    global _runtime_ready
    with _runtime_lock:
        if _runtime_ready:
            return
        torch.set_num_threads(1)
        try:
            torch.set_num_interop_threads(1)
        except RuntimeError:
            pass
        _runtime_ready = True


@lru_cache(maxsize=4)
def _load_at(path: str, mtime_ns: int) -> HybridRecommenderNet:
    model = HybridRecommenderNet(INPUT_DIM)
    if mtime_ns:
        state = torch.load(path, map_location="cpu", weights_only=True)
        model.load_state_dict(state)
    model.eval()
    return model


def load_model_hot(path: str | None = None) -> HybridRecommenderNet:
    """Devuelve el modelo ya cacheado, recargándolo si el artefacto cambió.

    El `stat()` cuesta microsegundos y permite que varios workers de la API
    vean los pesos entrenados por cualquiera de ellos (HA consistente).
    """
    target = str(path or MODEL_PATH)
    artifact = Path(target)
    mtime_ns = artifact.stat().st_mtime_ns if artifact.is_file() else 0
    return _load_at(target, mtime_ns)


@lru_cache(maxsize=4)
def load_model(path: str | None = None, device: str = "cpu") -> HybridRecommenderNet:
    """Carga el artefacto una sola vez por proceso (cache LRU)."""
    target = str(path or MODEL_PATH)
    model = HybridRecommenderNet(INPUT_DIM).to(device)
    if Path(target).is_file():
        state = torch.load(target, map_location=device, weights_only=True)
        model.load_state_dict(state)
    model.eval()
    return model


def predict_batch(model: HybridRecommenderNet, instances: list[list[float]]) -> np.ndarray:
    """Inferencia vectorizada en un único pase (sin bucles por candidato)."""
    if not instances:
        return np.empty(0, dtype=np.float32)
    with torch.inference_mode():
        x = torch.as_tensor(instances, dtype=torch.float32)
        out = model(x).squeeze(-1)
    return out.numpy().astype(np.float32)


def feature_importances(model: HybridRecommenderNet) -> list[float]:
    """Importancia relativa = |peso medio| de la primera capa, normalizada."""
    weights = torch.abs(model.net[0].weight).mean(dim=0).detach().numpy()
    total = weights.sum()
    if total == 0:
        return [0.0] * INPUT_DIM
    return np.round(weights / total, 4).tolist()


def architecture() -> dict[str, Any]:
    return {
        "name": "HybridRecommenderNet",
        "input_dim": INPUT_DIM,
        "layers": [
            {"type": "Linear", "in": INPUT_DIM, "out": HIDDEN_1},
            {"type": "ReLU", "activation": True},
            {"type": "Dropout", "p": DROPOUT},
            {"type": "Linear", "in": HIDDEN_1, "out": HIDDEN_2},
            {"type": "ReLU", "activation": True},
            {"type": "Linear", "in": HIDDEN_2, "out": 1},
            {"type": "Sigmoid", "activation": True},
        ],
        "features": list(FEATURE_NAMES),
        "feature_labels": list(FEATURE_LABELS),
    }


def state_summary(model: HybridRecommenderNet) -> dict[str, Any]:
    """Pesos y estadísticas por capa para el inspector del laboratorio."""
    layers: list[dict[str, Any]] = []
    for idx, module in enumerate(model.net):
        if not isinstance(module, nn.Linear):
            continue
        w = module.weight.detach().numpy()
        b = module.bias.detach().numpy()
        layers.append(
            {
                "layer_index": idx,
                "name": f"Linear_{idx}",
                "shape": list(w.shape),
                "params": int(w.size + b.size),
                "weight_mean": round(float(w.mean()), 5),
                "weight_std": round(float(w.std()), 5),
                "weight_min": round(float(w.min()), 5),
                "weight_max": round(float(w.max()), 5),
                "bias_mean": round(float(b.mean()), 5),
                "weights": np.round(w, 5).tolist(),
                "bias": np.round(b, 5).tolist(),
            }
        )
    return {
        "layers": layers,
        "total_params": sum(int(p.numel()) for p in model.parameters()),
        "trainable_params": sum(
            int(p.numel()) for p in model.parameters() if p.requires_grad
        ),
    }


def model_fingerprint(model: HybridRecommenderNet) -> str:
    """Hash corto del estado: permite ver si los pesos cambiaron tras entrenar."""
    digest = hashlib.sha256()
    for tensor in model.state_dict().values():
        digest.update(tensor.detach().numpy().tobytes())
    return digest.hexdigest()[:12]


def artifact_info() -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": str(MODEL_PATH),
        "exists": MODEL_PATH.is_file(),
        "size_bytes": MODEL_PATH.stat().st_size if MODEL_PATH.is_file() else 0,
        "modified_at": (
            time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(MODEL_PATH.stat().st_mtime))
            if MODEL_PATH.is_file()
            else None
        ),
    }
    return info


def save_model(model: HybridRecommenderNet, path: str | Path | None = None) -> str:
    target = Path(path or MODEL_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    torch.save(model.state_dict(), target)
    load_model.cache_clear()
    _load_at.cache_clear()
    return str(target)
