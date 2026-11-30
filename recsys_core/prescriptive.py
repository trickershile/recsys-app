"""Capa prescriptiva determinista: convierte P(compra) en siguiente mejor acción.

La red neuronal es la capa **predictiva** (probabilidad de compra). Esta capa es
la **prescriptiva**: decide qué hacer con esa probabilidad (cierre asistido,
bundle, descuento, recompra o nutrición) sin depender de un LLM externo.

Reglas deliberadamente simples y auditables para que el resultado sea repetible:
misma probabilidad + mismo contexto => misma acción.
"""

from __future__ import annotations

from typing import Any

from .data import CATALOGO, format_clp

# Umbrales de intención. Se exponen para poder testearlos y documentarlos.
HIGH_INTENT = 0.65
MEDIUM_INTENT = 0.45
LOW_INTENT = 0.30

# Bundle sugerido por categoría (producto complementario del catálogo).
BUNDLE_MAP: dict[str, str] = {
    "Deporte": "SKU-006",
    "Tecnología": "SKU-004",
    "Outdoor": "SKU-001",
    "Accesorios": "SKU-003",
}

# Acción -> (etiqueta, descuento, lift esperado relativo, prioridad comercial).
ACTION_CATALOG: dict[str, dict[str, Any]] = {
    "CIERRE_ASISTIDO": {
        "label": "Cierre asistido",
        "discount_pct": 0,
        "expected_lift_pct": 18.0,
        "priority": 5,
    },
    "BUNDLE": {
        "label": "Bundle inteligente",
        "discount_pct": 5,
        "expected_lift_pct": 22.0,
        "priority": 4,
    },
    "DESCUENTO": {
        "label": "Descuento táctico",
        "discount_pct": 10,
        "expected_lift_pct": 15.0,
        "priority": 3,
    },
    "RECOMPRA": {
        "label": "Recompra / recordatorio",
        "discount_pct": 0,
        "expected_lift_pct": 9.0,
        "priority": 2,
    },
    "NUTRIR": {
        "label": "Nutrición de demanda",
        "discount_pct": 0,
        "expected_lift_pct": 4.0,
        "priority": 1,
    },
}


def intent_band(probability: float) -> str:
    """Clasifica la probabilidad en una banda legible para negocio."""
    if probability >= HIGH_INTENT:
        return "alta"
    if probability >= MEDIUM_INTENT:
        return "media"
    if probability >= LOW_INTENT:
        return "baja"
    return "fría"


def next_best_action(
    product: dict[str, Any],
    probability: float,
    context: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Devuelve la prescripción determinista para un producto y su contexto.

    ``context`` admite ``views``, ``cart`` y ``affinity``. Si falta, se asume
    un contexto neutro; así la función sirve tanto para la UI como para la API.
    """
    context = context or {}
    views = int(context.get("views", 0) or 0)
    cart = int(context.get("cart", 0) or 0)
    affinity = float(context.get("affinity", 0.0) or 0.0)
    probability = max(0.0, min(float(probability), 1.0))
    band = intent_band(probability)

    # 1) Carrito abierto: el mejor cierre es facilitar la compra, no descontar.
    if cart > 0 and probability >= 0.45:
        action = "CIERRE_ASISTIDO"
        message = (
            f"El cliente ya tiene {cart} unidad(es) en el carrito. "
            "Refuerza stock, envío y garantía para cerrar sin erosionar margen."
        )
    # 2) Intención alta: maximizar ticket con un complemento.
    elif probability >= HIGH_INTENT:
        action = "BUNDLE"
        message = (
            "Intención alta sin carrito: propone un bundle con un producto "
            "complementario y un 5% por compra conjunta."
        )
    # 3) Intención media: descuento acotado y con urgencia.
    elif probability >= MEDIUM_INTENT:
        action = "DESCUENTO"
        message = (
            "Intención media: un 10% por tiempo limitado o envío gratis "
            "suele ser suficiente para mover la decisión."
        )
    # 4) Intención baja con señal de interés: recordatorio/recompra.
    elif probability >= LOW_INTENT or views >= 2 or affinity >= 0.80:
        action = "RECOMPRA"
        message = (
            "Hay señal de interés pero falta urgencia: activa un recordatorio "
            "personalizado o una recompra programada."
        )
    # 5) Sin señal suficiente: educar antes de promocionar.
    else:
        action = "NUTRIR"
        message = (
            "Señal débil: muestra beneficios, comparativas y prueba social "
            "antes de ofrecer un descuento."
        )

    meta = ACTION_CATALOG[action]
    bundle_id = BUNDLE_MAP.get(product.get("categoria", ""))
    bundle = next((p for p in CATALOGO if p["id"] == bundle_id), None)
    if bundle and bundle["id"] == product.get("id"):
        bundle = None

    price = float(product.get("precio", 0) or 0)
    expected_lift = float(meta["expected_lift_pct"])
    # Ingreso incremental esperado = precio * lift * probabilidad de la acción.
    expected_incremental = int(round(price * (expected_lift / 100.0) * max(probability, 0.1)))

    return {
        "product_id": product.get("id"),
        "product_name": product.get("nombre", product.get("id", "")),
        "purchase_probability": round(probability, 4),
        "intent": band,
        "action": action,
        "action_label": meta["label"],
        "priority": meta["priority"],
        "discount_pct": meta["discount_pct"],
        "expected_lift_pct": expected_lift,
        "expected_incremental_clp": expected_incremental,
        "bundle_with": bundle["id"] if bundle else None,
        "bundle_name": bundle["nombre"] if bundle else None,
        "message": message,
        "price_clp": int(price),
        "price_label": format_clp(price),
        "source": "local",
    }


def prescribe_ranked(
    ranked: list[dict[str, Any]],
    catalog: tuple[dict[str, Any], ...] | list[dict[str, Any]] = CATALOGO,
    context_by_product: dict[str, dict[str, Any]] | None = None,
    limit: int | None = None,
) -> list[dict[str, Any]]:
    """Genera prescripciones para un ranking ya ordenado por probabilidad."""
    products = {p["id"]: p for p in catalog}
    context_by_product = context_by_product or {}
    prescriptions: list[dict[str, Any]] = []
    for item in ranked:
        product_id = item.get("product_id")
        product = products.get(product_id)
        if not product:
            continue
        prescriptions.append(
            next_best_action(
                product,
                float(item.get("purchase_probability", 0.0)),
                context_by_product.get(product_id),
            )
        )
        if limit and len(prescriptions) >= limit:
            break
    return prescriptions


def prescriptions_summary(prescriptions: list[dict[str, Any]]) -> dict[str, Any]:
    """Agregados para el dashboard: mezcla de acciones e impacto esperado."""
    counts: dict[str, int] = {}
    for item in prescriptions:
        counts[item["action"]] = counts.get(item["action"], 0) + 1
    return {
        "total": len(prescriptions),
        "by_action": counts,
        "expected_incremental_clp": sum(
            int(item.get("expected_incremental_clp", 0)) for item in prescriptions
        ),
        "avg_expected_lift_pct": round(
            sum(float(item.get("expected_lift_pct", 0.0)) for item in prescriptions)
            / max(len(prescriptions), 1),
            2,
        ),
        "high_intent": sum(1 for item in prescriptions if item["intent"] == "alta"),
    }
