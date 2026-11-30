"""FastAPI Gateway de alta disponibilidad: inferencia, eventos y laboratorio.

- Múltiples workers uvicorn comparten pesos vía mtime de `model.pth` (hot reload).
- `/metrics` expone p50/p95/p99 y RPS para vigilar el objetivo < 200 ms.
- `/verify/hybrid` comprueba el pipeline completo: modelo → API → cola → worker.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

import numpy as np
import torch
import torch.nn as nn
from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel, Field

from recsys_core.config import (
    DATA_PATH,
    FEATURE_NAMES,
    INPUT_DIM,
    LOSSES,
    MODEL_PATH,
    OPTIMIZERS,
)
from recsys_core.data import make_training_data
from recsys_core.model import (
    HybridRecommenderNet,
    architecture,
    artifact_info,
    configure_runtime,
    feature_importances,
    load_model_hot,
    model_fingerprint,
    predict_batch,
    save_model,
    state_summary,
)
from recsys_core.queue import RabbitMQClient
from recsys_core.telemetry import read_worker_stats, write_worker_stats

configure_runtime()

# ---------------------------------------------------------------------------
# Estado global (por worker del proceso)
# ---------------------------------------------------------------------------
_state_lock = threading.Lock()
_train_lock = threading.Lock()
_metrics_lock = threading.Lock()
_mq = RabbitMQClient()
_started_at = time.time()

_samples: deque[tuple[float, float]] = deque(maxlen=4000)  # (epoch_s, ms)
_counters: dict[str, int] = {"total": 0, "errors": 0}
worker_stats: dict[str, Any] = {
    "events_processed": 0,
    "last_probability": None,
    "last_latency_ms": None,
    "last_event_at": None,
    "last_event_id": None,
}

_cache: dict[str, Any] = {"mtime": None, "model": None, "importances": None, "fingerprint": None}
train_config: dict[str, Any] = {
    "optimizer": "Adam",
    "learning_rate": 0.01,
    "loss": "BCE",
    "batch_size": 32,
    "last_training": None,
}


def current_snapshot() -> tuple[HybridRecommenderNet, list[float], str]:
    """Modelo + importancias + fingerprint consistentes con el artefacto en disco."""
    artifact = Path(MODEL_PATH)
    mtime = artifact.stat().st_mtime_ns if artifact.is_file() else 0
    with _state_lock:
        if _cache["mtime"] != mtime or _cache["model"] is None:
            model = load_model_hot(str(MODEL_PATH))
            _cache.update(
                mtime=mtime,
                model=model,
                importances=feature_importances(model),
                fingerprint=model_fingerprint(model),
            )
        return _cache["model"], _cache["importances"], _cache["fingerprint"]


def invalidate_snapshot() -> None:
    with _state_lock:
        _cache["mtime"] = None


def snapshot_worker_stats() -> dict[str, Any]:
    """Combina el heartbeat local con el estado compartido por los workers de API."""
    shared = read_worker_stats()
    with _state_lock:
        worker_stats.update({k: v for k, v in shared.items() if v is not None})
        return dict(worker_stats)


def latency_summary() -> dict[str, Any]:
    """Percentiles sobre la ventana deslizante de 60 s (misma que el RPS)."""
    cutoff = time.time() - 60
    with _metrics_lock:
        window = [(ts, ms) for ts, ms in _samples if ts >= cutoff]
        total = _counters["total"]
        errors = _counters["errors"]
    values = sorted(ms for _, ms in window)
    if not values:
        return {"requests": total, "errors": errors, "rps_60s": 0.0, "p50_ms": 0.0, "p95_ms": 0.0, "p99_ms": 0.0, "max_ms": 0.0}
    at = lambda q: values[min(int(q * (len(values) - 1)), len(values) - 1)]
    return {
        "requests": total,
        "errors": errors,
        "window_seconds": 60,
        "rps_60s": round(len(window) / 60, 2),
        "p50_ms": round(at(0.50), 3),
        "p95_ms": round(at(0.95), 3),
        "p99_ms": round(at(0.99), 3),
        "max_ms": round(values[-1], 3),
    }


@asynccontextmanager
async def lifespan(_app: FastAPI):
    yield
    _mq.close()


app = FastAPI(
    title="RecSys Híbrido E-Commerce — API + Laboratorio",
    version="2.1.0",
    description="Inferencia PyTorch, cola RabbitMQ, reentrenamiento en caliente y SLO de latencia.",
    lifespan=lifespan,
)


@app.middleware("http")
async def observe_latency(request: Request, call_next):
    started = time.perf_counter()
    try:
        response = await call_next(request)
        status = response.status_code
    except Exception:
        status = 500
        raise
    finally:
        elapsed_ms = (time.perf_counter() - started) * 1000
        with _metrics_lock:
            _samples.append((time.time(), elapsed_ms))
            _counters["total"] += 1
            if status >= 400:
                _counters["errors"] += 1
    return response  # pragma: no cover


# ---------------------------------------------------------------------------
# Esquemas
# ---------------------------------------------------------------------------
class FeatureVector(BaseModel):
    product_id: str
    user_category_affinity: float = Field(ge=0.0, le=1.0)
    past_views_product: int = Field(ge=0)
    past_cart_adds: int = Field(ge=0)
    product_popularity: float = Field(ge=0.0, le=1.0)
    price_ratio_user_avg: float = Field(gt=0.0)


class RecommendRequest(BaseModel):
    user_id: str
    candidates: list[FeatureVector] = Field(min_length=1, max_length=200)
    threshold: float = Field(default=0.5, ge=0.0, le=1.0)


class UserEvent(BaseModel):
    user_id: str
    product_id: str
    event_type: str
    features: list[float] = Field(min_length=INPUT_DIM, max_length=INPUT_DIM)
    event_id: str | None = None
    timestamp: float | None = None


class WorkerStats(BaseModel):
    events_processed: int
    last_probability: float | None = None
    last_latency_ms: float | None = None
    last_event_id: str | None = None
    worker_id: str | None = None


class TrainRequest(BaseModel):
    epochs: int = Field(default=20, ge=1, le=200)
    learning_rate: float = Field(default=0.01, gt=0.0, le=1.0)
    optimizer: Literal["Adam", "AdamW", "SGD", "RMSprop"] = "Adam"
    loss: Literal["BCE", "MSE"] = "BCE"
    batch_size: int = Field(default=32, ge=1, le=512)
    seed: int = Field(default=42, ge=0)
    n_samples: int = Field(default=600, ge=100, le=20000)
    use_csv: bool = False
    apply_weights: bool = True
    persist: bool = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _vectorize(candidates: list[FeatureVector]) -> list[list[float]]:
    return [
        [
            c.user_category_affinity,
            c.past_views_product,
            c.past_cart_adds,
            c.product_popularity,
            c.price_ratio_user_avg,
        ]
        for c in candidates
    ]


def _make_optimizer(name: str, params: Any, lr: float) -> torch.optim.Optimizer:
    if name == "SGD":
        return torch.optim.SGD(params, lr=lr, momentum=0.9)
    if name == "RMSprop":
        return torch.optim.RMSprop(params, lr=lr)
    if name == "AdamW":
        return torch.optim.AdamW(params, lr=lr)
    return torch.optim.Adam(params, lr=lr)


def _evaluate(net: HybridRecommenderNet, x: torch.Tensor, y: torch.Tensor, criterion: nn.Module) -> tuple[float, float]:
    with torch.inference_mode():
        out = net(x)
        loss = float(criterion(out, y).item())
        acc = float(((out >= 0.5).float() == y).float().mean().item())
    return round(loss, 6), round(acc, 6)


# ---------------------------------------------------------------------------
# Operación y SLO
# ---------------------------------------------------------------------------
@app.get("/health")
async def health_check() -> dict[str, Any]:
    model, _importances, fingerprint = current_snapshot()
    return {
        "status": "ok",
        "model_loaded": fingerprint is not None,
        "model_fingerprint": fingerprint,
        "uptime_seconds": round(time.time() - _started_at, 1),
        "artifact": artifact_info(),
        "queue": _mq.stats(),
        "latency": latency_summary(),
        "workers": snapshot_worker_stats()["events_processed"],
    }


@app.get("/metrics")
async def metrics() -> dict[str, Any]:
    return {
        "target_p95_ms": 200,
        "slo_met": latency_summary()["p95_ms"] < 200,
        **latency_summary(),
        "uptime_seconds": round(time.time() - _started_at, 1),
    }


@app.get("/queue/stats")
async def queue_stats() -> dict[str, Any]:
    return _mq.stats()


@app.post("/worker/stats")
def report_worker_stats(stats: WorkerStats) -> dict[str, str]:
    payload = {
        "events_processed": stats.events_processed,
        "last_probability": stats.last_probability,
        "last_latency_ms": stats.last_latency_ms,
        "last_event_id": stats.last_event_id,
        "last_event_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "worker_id": stats.worker_id,
    }
    with _state_lock:
        worker_stats.update(payload)
    write_worker_stats(payload)
    return {"status": "ok"}


@app.get("/verify/hybrid")
async def verify_hybrid() -> dict[str, Any]:
    """Verificación ejecutable del sistema híbrido (no solo documentación)."""
    model, importances, fingerprint = current_snapshot()
    shapes = [list(layer["shape"]) for layer in state_summary(model)["layers"]]
    queue = _mq.stats()
    stats = snapshot_worker_stats()
    checks = {
        "modelo_pytorch_cargado": fingerprint is not None,
        "topologia_5_32_16_1": shapes == [[32, 5], [16, 32], [1, 16]],
        "importancias_normalizadas": abs(sum(importances) - 1.0) < 0.01,
        "broker_rabbitmq_activo": queue.get("available", False),
        "consumidor_conectado": queue.get("consumers", 0) >= 1,
        "worker_ejecuto_inferencia": stats["events_processed"] > 0,
        "ruta_async_verificada": stats["last_probability"] is not None,
        "latencia_p95_menor_200ms": latency_summary()["p95_ms"] < 200,
    }
    return {
        "hybrid_ok": all(checks.values()),
        "checks": checks,
        "fingerprint": fingerprint,
        "worker": stats,
        "queue": queue,
        "latency": latency_summary(),
        "arquitectura": "Streamlit -> FastAPI/PyTorch -> RabbitMQ -> Worker PyTorch",
    }


# ---------------------------------------------------------------------------
# Inferencia
# ---------------------------------------------------------------------------
@app.post("/recommend")
async def get_recommendations(req: RecommendRequest) -> dict[str, Any]:
    started = time.perf_counter()
    model, current_importances, current_fingerprint = current_snapshot()
    probs = predict_batch(model, _vectorize(req.candidates))
    ranked = [
        {
            "product_id": cand.product_id,
            "purchase_probability": float(prob),
            "recommended": bool(prob >= req.threshold),
        }
        for cand, prob in zip(req.candidates, probs)
    ]
    ranked.sort(key=lambda item: item["purchase_probability"], reverse=True)

    return {
        "user_id": req.user_id,
        "threshold": req.threshold,
        "count": len(ranked),
        "recommendations": ranked,
        "feature_importances": dict(zip(FEATURE_NAMES, current_importances)),
        "model_fingerprint": current_fingerprint,
        "inference_ms": round((time.perf_counter() - started) * 1000, 3),
    }


@app.post("/events")
def publish_event(event: UserEvent) -> dict[str, Any]:
    result = _mq.publish(event.model_dump(exclude_none=True))
    if result["status"] != "queued":
        raise HTTPException(status_code=503, detail=result)
    return result


# ---------------------------------------------------------------------------
# Laboratorio del modelo
# ---------------------------------------------------------------------------
@app.get("/model/info")
async def model_info() -> dict[str, Any]:
    model, current_importances, current_fingerprint = current_snapshot()
    return {
        "architecture": architecture(),
        "weights": state_summary(model),
        "feature_importances": dict(zip(FEATURE_NAMES, current_importances)),
        "fingerprint": current_fingerprint,
        "training": dict(train_config),
        "artifact": artifact_info(),
        "available_optimizers": list(OPTIMIZERS),
        "available_losses": list(LOSSES),
    }


@app.post("/model/train")
def train_model(cfg: TrainRequest) -> dict[str, Any]:
    """Entrena en caliente; al aplicar pesos los persistimos para todos los workers."""
    with _train_lock:
        if cfg.use_csv and not DATA_PATH.is_file():
            raise HTTPException(
                status_code=400,
                detail=f"No existe {DATA_PATH}. Sube un train.csv con las 5 features y 'purchased'.",
            )
        try:
            x_np, y_np, source = make_training_data(
                n=cfg.n_samples,
                seed=cfg.seed,
                csv_path=str(DATA_PATH) if cfg.use_csv else None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        rng = np.random.default_rng(cfg.seed)
        perm = rng.permutation(len(y_np))
        split = int(len(perm) * 0.8)
        tr = torch.as_tensor(perm[:split], dtype=torch.long)
        va = torch.as_tensor(perm[split:], dtype=torch.long)

        x = torch.as_tensor(x_np, dtype=torch.float32)
        y = torch.as_tensor(y_np, dtype=torch.float32).unsqueeze(1)

        base_model, before_importances, before_fingerprint = current_snapshot()
        net = HybridRecommenderNet(INPUT_DIM)
        original_state = {k: v.detach().clone() for k, v in base_model.state_dict().items()}
        net.load_state_dict(original_state)
        net.train()

        criterion = nn.BCELoss() if cfg.loss == "BCE" else nn.MSELoss()
        optimizer = _make_optimizer(cfg.optimizer, net.parameters(), cfg.learning_rate)

        history: list[dict[str, float]] = []
        started = time.perf_counter()

        for epoch in range(1, cfg.epochs + 1):
            order = torch.as_tensor(rng.permutation(tr), dtype=torch.long)
            epoch_loss = 0.0
            seen = 0
            for start in range(0, len(order), cfg.batch_size):
                idx = order[start : start + cfg.batch_size]
                optimizer.zero_grad(set_to_none=True)
                loss = criterion(net(x[idx]), y[idx])
                loss.backward()
                optimizer.step()
                epoch_loss += float(loss.item()) * len(idx)
                seen += len(idx)

            train_loss, train_acc = _evaluate(net, x[tr], y[tr], criterion)
            val_loss, val_acc = _evaluate(net, x[va], y[va], criterion)
            history.append(
                {
                    "epoch": epoch,
                    "train_loss": round(epoch_loss / max(seen, 1), 6),
                    "train_acc": train_acc,
                    "val_loss": val_loss,
                    "val_acc": val_acc,
                }
            )

        duration = round((time.perf_counter() - started) * 1000, 1)
        net.eval()
        weight_delta = round(
            float(
                np.mean(
                    [
                        float((net.state_dict()[k].detach() - original_state[k]).abs().mean().item())
                        for k in original_state
                    ]
                )
            ),
            6,
        )

        applied = cfg.apply_weights
        persisted = applied or cfg.persist  # consistencia entre workers
        after_importances = list(before_importances)
        after_fingerprint = before_fingerprint
        if applied:
            save_model(net, MODEL_PATH)  # invalida cachés y actualiza mtime
            invalidate_snapshot()
            after_importances = feature_importances(net)
            after_fingerprint = model_fingerprint(net)

        train_config.update(
            {
                "optimizer": cfg.optimizer,
                "learning_rate": cfg.learning_rate,
                "loss": cfg.loss,
                "batch_size": cfg.batch_size,
                "last_training": {
                    "epochs": cfg.epochs,
                    "seed": cfg.seed,
                    "dataset": source,
                    "duration_ms": duration,
                    "applied": applied,
                    "persisted": persisted,
                    "final_train_loss": history[-1]["train_loss"],
                    "final_val_loss": history[-1]["val_loss"],
                    "final_val_acc": history[-1]["val_acc"],
                    "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                },
            }
        )

        return {
            "status": "trained",
            "source": source,
            "duration_ms": duration,
            "applied": applied,
            "persisted": persisted,
            "history": history,
            "weights_before": dict(zip(FEATURE_NAMES, before_importances)),
            "weights_after": dict(zip(FEATURE_NAMES, after_importances)),
            "fingerprint_before": before_fingerprint,
            "fingerprint_after": after_fingerprint,
            "weight_delta": weight_delta,
            "final": history[-1],
            "artifact": artifact_info(),
        }


@app.post("/model/reset")
def reset_model() -> dict[str, Any]:
    from recsys_core.model import _load_at  # cache de artefacto

    _load_at.cache_clear()
    invalidate_snapshot()
    _model, _imps, fingerprint = current_snapshot()
    return {"status": "reset", "fingerprint": fingerprint, "artifact": artifact_info()}
