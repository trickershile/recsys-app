"""Catálogo, perfiles y generación vectorizada de datos de entrenamiento."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from .config import DATA_PATH, DEFAULT_SEED, FEATURE_NAMES

CATALOGO: tuple[dict[str, Any], ...] = (
    {
        "id": "SKU-001",
        "nombre": "Zapatillas Running Carbon",
        "categoria": "Deporte",
        "precio": 68990,
        "pop": 0.86,
        "icono": "👟",
        "desc": "Amortiguación reactiva para entrenamiento diario.",
        "specs": ["Peso 245 g", "Drop 8 mm", "Malla transpirable"],
        "color": "#10b981",
    },
    {
        "id": "SKU-002",
        "nombre": "Chaqueta Outdoor Gore-Tex",
        "categoria": "Outdoor",
        "precio": 115000,
        "pop": 0.62,
        "icono": "🧥",
        "desc": "Impermeable cortaviento para alta montaña.",
        "specs": ["Membrana 3 capas", "Costuras selladas", "Capucha ajustable"],
        "color": "#0ea5e9",
    },
    {
        "id": "SKU-003",
        "nombre": "Audífonos Sport ANC Pro",
        "categoria": "Tecnología",
        "precio": 39990,
        "pop": 0.91,
        "icono": "🎧",
        "desc": "Cancelación activa y resistencia al sudor IPX7.",
        "specs": ["ANC adaptativo", "36 h batería", "IPX7"],
        "color": "#8b5cf6",
    },
    {
        "id": "SKU-004",
        "nombre": "Mochila Urbana Antirrobo",
        "categoria": "Accesorios",
        "precio": 44990,
        "pop": 0.74,
        "icono": "🎒",
        "desc": "Compartimento acolchado 16'' con puerto USB.",
        "specs": ["18 L capacidad", "Puerto USB", "Cierre antirrobo"],
        "color": "#f59e0b",
    },
    {
        "id": "SKU-005",
        "nombre": "Smartwatch GPS Multisport",
        "categoria": "Tecnología",
        "precio": 89990,
        "pop": 0.83,
        "icono": "⌚",
        "desc": "Monitoreo cardíaco continuo y métricas VO2.",
        "specs": ["GPS dual banda", "VO2 max", "7 días batería"],
        "color": "#ef4444",
    },
    {
        "id": "SKU-006",
        "nombre": "Botella Térmica Acero 1L",
        "categoria": "Deporte",
        "precio": 19990,
        "pop": 0.79,
        "icono": "🧴",
        "desc": "Mantiene temperatura fría hasta por 24 horas.",
        "specs": ["Acero inoxidable", "24 h frío", "Boca ancha"],
        "color": "#14b8a6",
    },
)

PERFILES: dict[str, dict[str, Any]] = {
    "Ana (Deportista Frecuente)": {
        "id": "USR-1042",
        "ticket_prom": 65000,
        "afinidades": {"Deporte": 0.92, "Tecnología": 0.68, "Outdoor": 0.45, "Accesorios": 0.30},
    },
    "Carlos (Tech & Gadgets)": {
        "id": "USR-2088",
        "ticket_prom": 75000,
        "afinidades": {"Tecnología": 0.95, "Accesorios": 0.78, "Deporte": 0.30, "Outdoor": 0.25},
    },
    "Sofía (Exploradora Outdoor)": {
        "id": "USR-3015",
        "ticket_prom": 95000,
        "afinidades": {"Outdoor": 0.94, "Deporte": 0.72, "Accesorios": 0.60, "Tecnología": 0.35},
    },
    "Visitante Nuevo (Cold-Start)": {
        "id": "USR-9999",
        "ticket_prom": 50000,
        "afinidades": {"Deporte": 0.35, "Tecnología": 0.35, "Outdoor": 0.35, "Accesorios": 0.35},
    },
}

COLD_START_PROFILE_NAME = "Visitante Nuevo (Cold-Start)"


def cold_start_profile() -> dict[str, Any]:
    """Perfil neutro usado cuando no hay historial o el usuario no es reconocido."""
    return PERFILES[COLD_START_PROFILE_NAME]


def profile_by_id(user_id: str | None) -> dict[str, Any] | None:
    """Busca un perfil por id; devuelve None si el usuario es desconocido."""
    return next((p for p in PERFILES.values() if p["id"] == user_id), None)


def has_history(interacciones: dict[str, dict[str, int]]) -> bool:
    """True si existe al menos un view/cart real en la sesión."""
    return any(v["views"] > 0 or v["cart"] > 0 for v in interacciones.values())


def build_cold_start_candidates() -> list[dict[str, Any]]:
    """Candidatos con afinidades neutras y cero interacciones previas."""
    return build_candidates(cold_start_profile(), empty_interactions())


CATEGORIAS = ("Todas", "Deporte", "Tecnología", "Outdoor", "Accesorios")


def empty_interactions() -> dict[str, dict[str, int]]:
    return {p["id"]: {"views": 0, "cart": 0} for p in CATALOGO}


def build_candidates(perfil: dict[str, Any], interacciones: dict[str, dict[str, int]]) -> list[dict[str, Any]]:
    """Construye el vector de 5 features por producto (mismo orden que el modelo)."""
    return [
        {
            "product_id": p["id"],
            "user_category_affinity": perfil["afinidades"][p["categoria"]],
            "past_views_product": interacciones[p["id"]]["views"],
            "past_cart_adds": interacciones[p["id"]]["cart"],
            "product_popularity": p["pop"],
            "price_ratio_user_avg": round(p["precio"] / perfil["ticket_prom"], 2),
        }
        for p in CATALOGO
    ]


def explain_reason(product: dict[str, Any], inter: dict[str, int], affinity: float, price_ratio: float) -> str:
    if inter["cart"] > 0:
        return f"Intención alta: {inter['cart']} ud(s) en carrito"
    if inter["views"] >= 2:
        return f"Interés recurrente: visto {inter['views']} veces"
    if affinity >= 0.80:
        return f"Alta afinidad con {product['categoria']} ({int(affinity * 100)}%)"
    if price_ratio <= 0.85:
        return "Precio atractivo vs. tu ticket promedio"
    return f"Popularidad en tienda ({int(product['pop'] * 100)}%)"


def make_training_data(n: int = 600, seed: int = DEFAULT_SEED, csv_path: str | Path | None = None) -> tuple[np.ndarray, np.ndarray, str]:
    """Dataset sintético vectorizado o CSV real, sin bucles Python."""
    path = Path(csv_path or DATA_PATH)
    if path.is_file():
        df = pd.read_csv(path)
        missing = [c for c in (*FEATURE_NAMES, "purchased") if c not in df.columns]
        if missing:
            raise ValueError(f"train.csv le faltan columnas: {missing}")
        x = df[list(FEATURE_NAMES)].to_numpy(dtype=np.float32)
        y = df["purchased"].to_numpy(dtype=np.float32)
        return x, y, f"CSV: {path.name} ({len(df)} filas)"

    rng = np.random.default_rng(seed)
    affinity = rng.random(n)
    views = rng.integers(0, 8, n)
    cart = rng.integers(0, 3, n)
    popularity = rng.random(n)
    price = rng.uniform(0.5, 2.0, n)

    score = 2.0 * affinity + 0.30 * views + 1.2 * cart + 1.0 * popularity - 1.1 * price
    probs = 1.0 / (1.0 + np.exp(-(score - 1.5)))
    # Etiquetas estocásticas (Bernoulli): curvas de loss más realistas que un umbral duro.
    y = (rng.random(n) < probs).astype(np.float32)
    x = np.column_stack([affinity, views, cart, popularity, price]).astype(np.float32)
    return x, y, f"Sintético (seed={seed}, n={n})"


def format_clp(value: int | float) -> str:
    return f"${int(value):,}".replace(",", ".")
