"""SageMaker Training Job: entrena HybridRecommenderNet y empaqueta model.tar.gz.

Uso local:
    python aws/train_pytorch.py --train-dir aws/data --test-dir aws/data --model-dir aws/data

Uso en SageMaker:
    el script lee los canales /opt/ml/input/data/train y /opt/ml/input/data/test
    y escribe model.pth, metrics.json y model.tar.gz en /opt/ml/model.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import torch.nn as nn

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from recsys_core.config import FEATURE_NAMES, INPUT_DIM  # noqa: E402
from recsys_core.model import (  # noqa: E402
    HybridRecommenderNet,
    configure_runtime,
    model_fingerprint,
    save_model,
)


def read_split(directory: Path, filename: str) -> tuple[torch.Tensor, torch.Tensor]:
    path = directory / filename
    if not path.is_file():
        raise FileNotFoundError(f"No existe {path}")
    df = pd.read_csv(path)
    missing = [c for c in (*FEATURE_NAMES, "purchased") if c not in df.columns]
    if missing:
        raise ValueError(f"{path.name} le faltan columnas: {missing}")
    x = torch.as_tensor(df[list(FEATURE_NAMES)].to_numpy(dtype=np.float32))
    y = torch.as_tensor(df["purchased"].to_numpy(dtype=np.float32)).unsqueeze(1)
    return x, y


def make_optimizer(name: str, params, lr: float) -> torch.optim.Optimizer:
    if name == "SGD":
        return torch.optim.SGD(params, lr=lr, momentum=0.9)
    if name == "RMSprop":
        return torch.optim.RMSprop(params, lr=lr)
    if name == "AdamW":
        return torch.optim.AdamW(params, lr=lr)
    return torch.optim.Adam(params, lr=lr)


def classification_metrics(y_true: torch.Tensor, probs: torch.Tensor) -> dict[str, float]:
    pred = (probs >= 0.5).float()
    tp = float(((pred == 1) & (y_true == 1)).sum().item())
    fp = float(((pred == 1) & (y_true == 0)).sum().item())
    tn = float(((pred == 0) & (y_true == 0)).sum().item())
    fn = float(((pred == 0) & (y_true == 1)).sum().item())
    accuracy = (tp + tn) / max(tp + fp + tn + fn, 1.0)
    precision = tp / max(tp + fp, 1.0)
    recall = tp / max(tp + fn, 1.0)
    f1 = 2 * precision * recall / max(precision + recall, 1e-9)
    return {
        "accuracy": round(accuracy, 6),
        "precision": round(precision, 6),
        "recall": round(recall, 6),
        "f1_score": round(f1, 6),
        "tp": int(tp), "fp": int(fp), "tn": int(tn), "fn": int(fn),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train-dir", default=os.getenv("SM_CHANNEL_TRAIN", "/opt/ml/input/data/train"))
    parser.add_argument("--test-dir", default=os.getenv("SM_CHANNEL_TEST", "/opt/ml/input/data/test"))
    parser.add_argument("--model-dir", default=os.getenv("SM_MODEL_DIR", "/opt/ml/model"))
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--lr", type=float, default=0.01)
    parser.add_argument("--optimizer", default="Adam", choices=["Adam", "AdamW", "SGD", "RMSprop"])
    parser.add_argument("--loss", default="BCE", choices=["BCE", "MSE"])
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    configure_runtime()
    torch.manual_seed(args.seed)
    np.random.seed(args.seed)

    train_dir, test_dir, model_dir = Path(args.train_dir), Path(args.test_dir), Path(args.model_dir)
    model_dir.mkdir(parents=True, exist_ok=True)
    x_train, y_train = read_split(train_dir, "train.csv")
    x_test, y_test = read_split(test_dir, "test.csv")

    net = HybridRecommenderNet(INPUT_DIM)
    criterion = nn.BCELoss() if args.loss == "BCE" else nn.MSELoss()
    optimizer = make_optimizer(args.optimizer, net.parameters(), args.lr)
    net.train()

    history: list[dict[str, float]] = []
    rng = np.random.default_rng(args.seed)
    for epoch in range(1, args.epochs + 1):
        order = torch.as_tensor(rng.permutation(len(y_train)), dtype=torch.long)
        total_loss = 0.0
        for start in range(0, len(order), args.batch_size):
            idx = order[start : start + args.batch_size]
            optimizer.zero_grad(set_to_none=True)
            loss = criterion(net(x_train[idx]), y_train[idx])
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(idx)
        history.append({"epoch": epoch, "train_loss": round(total_loss / len(y_train), 6)})

    net.eval()
    with torch.inference_mode():
        probs = net(x_test).squeeze(-1)
        test_loss = float(criterion(net(x_test), y_test).item())
    metrics = {
        "framework": "pytorch",
        "architecture": "HybridRecommenderNet",
        "shape": [INPUT_DIM, 32, 16, 1],
        "optimizer": args.optimizer,
        "loss": args.loss,
        "learning_rate": args.lr,
        "epochs": args.epochs,
        "train_rows": len(y_train),
        "test_rows": len(y_test),
        "test_loss": round(test_loss, 6),
        **classification_metrics(y_test.squeeze(1), probs),
    }

    artifact = model_dir / "model.pth"
    save_model(net, artifact)
    metrics["fingerprint"] = model_fingerprint(net)
    (model_dir / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    archive = model_dir / "model.tar.gz"
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(artifact, arcname="model.pth")
        tar.add(model_dir / "metrics.json", arcname="metrics.json")

    print(json.dumps({"status": "trained", "artifact": str(archive), **metrics}, indent=2))


if __name__ == "__main__":
    main()
