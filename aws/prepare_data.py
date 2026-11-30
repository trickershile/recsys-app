"""Genera los CSV que se suben a S3: train.csv, test.csv y catalogo_shopify.csv."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from recsys_core.config import FEATURE_NAMES  # noqa: E402
from recsys_core.data import CATALOGO, make_training_data  # noqa: E402

DATA_DIR = Path(__file__).resolve().parent / "data"


def save_split(filename: str, n: int, seed: int) -> None:
    # Un path inexistente fuerza el dataset sintético sin depender de train.csv local.
    x, y, _ = make_training_data(n=n, seed=seed, csv_path=DATA_DIR / "__no_csv__.csv")
    df = pd.DataFrame(x, columns=list(FEATURE_NAMES))
    df["purchased"] = y.astype(int)
    df.to_csv(DATA_DIR / filename, index=False)
    print(f"{filename}: {len(df)} filas")


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    save_split("train.csv", n=600, seed=42)
    save_split("test.csv", n=200, seed=7)

    rows = []
    for product in CATALOGO:
        rows.append(
            {
                "id": product["id"],
                "nombre": product["nombre"],
                "categoria": product["categoria"],
                "precio": product["precio"],
                "pop": product["pop"],
                "icono": product["icono"],
                "desc": product["desc"],
                "specs": "|".join(product["specs"]),
                "color": product["color"],
            }
        )
    pd.DataFrame(rows).to_csv(DATA_DIR / "catalogo_shopify.csv", index=False)
    print(f"catalogo_shopify.csv: {len(rows)} filas")


if __name__ == "__main__":
    main()
