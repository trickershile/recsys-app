"""Simulación determinista de resultados de negocio para el dashboard ejecutivo.

No hay ventas reales en la demo, así que el dashboard no debe inventar cifras
distintas en cada refresco. Este módulo deriva un escenario **reproducible** a
partir de la probabilidad media del modelo, la mezcla de prescripciones y un
fingerprint estable. Las hipótesis se devuelven junto a los números para que el
dashboard y la UI sean auditables.
"""

from __future__ import annotations

import math
import random
from typing import Any

from .data import CATALOGO

BASELINE_CVR = 0.042
COST_PER_SESSION_CLP = 150
DEFAULT_SESSIONS = 5000


def _seed_from(fingerprint: str) -> int:
    try:
        return int(str(fingerprint)[:8], 16)
    except (TypeError, ValueError):
        return 42


def _normal_cdf(z: float) -> float:
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def _two_proportion_p_value(c1: int, n1: int, c2: int, n2: int) -> float:
    """p-value bilateral para dos proporciones (aprox. normal)."""
    if n1 <= 0 or n2 <= 0:
        return 1.0
    p1, p2 = c1 / n1, c2 / n2
    pooled = (c1 + c2) / (n1 + n2)
    se = math.sqrt(pooled * (1.0 - pooled) * (1.0 / n1 + 1.0 / n2))
    if se == 0:
        return 1.0
    z = abs(p2 - p1) / se
    return max(0.0, min(1.0, 2.0 * (1.0 - _normal_cdf(z))))


def simulate_business(
    ranked: list[dict[str, Any]],
    prescriptions: list[dict[str, Any]],
    fingerprint: str = "",
    sessions: int = DEFAULT_SESSIONS,
    days: int = 14,
    catalog: tuple[dict[str, Any], ...] | list[dict[str, Any]] = CATALOGO,
) -> dict[str, Any]:
    """Devuelve GMV, embudo, uplift y series diarias de forma determinista."""
    top = sorted(ranked, key=lambda r: r.get("purchase_probability", 0.0), reverse=True)[:3]
    avg_prob = (
        sum(float(r.get("purchase_probability", 0.0)) for r in top) / len(top)
        if top
        else 0.35
    )
    high_intent = sum(1 for p in prescriptions if p.get("intent") == "alta")
    high_share = high_intent / max(len(prescriptions), 1)

    # Uplift relativo calibrado con la señal del modelo y la mezcla prescriptiva.
    relative_lift = 0.15 + 0.55 * avg_prob + 0.18 * high_share
    treatment_cvr = min(0.35, BASELINE_CVR * (1.0 + relative_lift))
    baseline_purchases = int(round(sessions * BASELINE_CVR))
    purchases = int(round(sessions * treatment_cvr))

    product_prices = {p["id"]: float(p.get("precio", 0)) for p in catalog}
    if top and sum(product_prices.get(r.get("product_id"), 0) for r in top) > 0:
        weights = [float(r.get("purchase_probability", 0.0)) or 0.01 for r in top]
        aov = sum(
            product_prices.get(r.get("product_id"), 0) * w for r, w in zip(top, weights)
        ) / sum(weights)
    else:
        aov = sum(product_prices.values()) / max(len(product_prices), 1)

    gmv = int(round(purchases * aov))
    baseline_gmv = int(round(baseline_purchases * aov))
    incremental = gmv - baseline_gmv
    investment = sessions * COST_PER_SESSION_CLP

    # Embudo monótono por construcción (sesiones >= vistas >= carrito >= checkout >= compras).
    views = int(round(sessions * 0.64))
    add_to_cart = int(round(max(purchases * 2.4, sessions * 0.10)))
    add_to_cart = min(add_to_cart, views)
    checkout = int(round(max(purchases / 0.72, add_to_cart * 0.58)))
    checkout = max(purchases, min(checkout, add_to_cart))
    funnel = [
        {"stage": "Sesiones", "count": sessions},
        {"stage": "Vistas de producto", "count": views},
        {"stage": "Agregados al carrito", "count": add_to_cart},
        {"stage": "Checkout iniciado", "count": checkout},
        {"stage": "Compras", "count": purchases},
    ]

    rng = random.Random(_seed_from(fingerprint))
    weights = [0.82 + rng.random() * 0.36 for _ in range(days)]
    total_weight = sum(weights)
    # Distribución exacta: la suma diaria reconcilia con los totales del escenario.
    sessions_per_day = [
        int(round(sessions * weight / total_weight)) for weight in weights
    ]
    sessions_per_day[-1] += sessions - sum(sessions_per_day)
    purchases_per_day = [
        int(round(purchases * weight / total_weight)) for weight in weights
    ]
    purchases_per_day[-1] += purchases - sum(purchases_per_day)
    revenues = [int(round(gmv * weight / total_weight)) for weight in weights]
    revenues[-1] += gmv - sum(revenues)

    daily: list[dict[str, Any]] = []
    running = 0
    for day, (day_sessions, day_purchases, day_revenue) in enumerate(
        zip(sessions_per_day, purchases_per_day, revenues), start=1
    ):
        running += day_revenue
        daily.append(
            {
                "day": f"D{day}",
                "sessions": day_sessions,
                "purchases": day_purchases,
                "revenue_clp": day_revenue,
                "cumulative_clp": running,
            }
        )

    p_value = _two_proportion_p_value(
        baseline_purchases, sessions, purchases, sessions
    )
    coverage = len(ranked) / max(len(catalog), 1) * 100

    return {
        "simulated": True,
        "sessions": sessions,
        "period_days": days,
        "gmv_clp": gmv,
        "gmv_label": f"${gmv:,}".replace(",", "."),
        "baseline_gmv_clp": baseline_gmv,
        "incremental_revenue_clp": incremental,
        "incremental_revenue_label": f"${incremental:,}".replace(",", "."),
        "aov_clp": int(round(aov)),
        "aov_label": f"${int(round(aov)):,}".replace(",", "."),
        "baseline_cvr": round(BASELINE_CVR, 4),
        "treatment_cvr": round(treatment_cvr, 4),
        "conversion_rate": round(treatment_cvr * 100, 2),
        "baseline_conversion_rate": round(BASELINE_CVR * 100, 2),
        "relative_lift_pct": round((treatment_cvr / BASELINE_CVR - 1.0) * 100, 2),
        "incremental_purchases": purchases - baseline_purchases,
        "purchases": purchases,
        "baseline_purchases": baseline_purchases,
        "p_value": round(p_value, 6),
        "p_value_label": "< 0.0001" if p_value < 0.0001 else f"{p_value:.4f}",
        "statistically_significant": p_value < 0.05,
        "roi": round(incremental / investment, 2) if investment else 0.0,
        "investment_clp": investment,
        "precision_at_3": round(avg_prob, 4),
        "coverage_pct": round(coverage, 2),
        "funnel": funnel,
        "daily": daily,
        "assumptions": [
            f"{sessions} sesiones simuladas durante {days} días.",
            f"Conversión base {BASELINE_CVR * 100:.1f}% (control).",
            "Uplift relativo = 15% + 55% × P(compra) media del top 3 + 18% × share de intención alta.",
            f"Costo de operación/modelo: {COST_PER_SESSION_CLP} CLP por sesión.",
            "Cifras reproducibles: dependen del fingerprint del modelo, no del azar del render.",
        ],
    }
