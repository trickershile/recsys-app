"""Shopify AI Storefront — demo interactiva (Streamlit).

Arquitectura:
  Streamlit (esta UI)  --POST /recommend-->  FastAPI + PyTorch (api.py)
                       --POST /events---->  RabbitMQ -> worker.py (inferencia async)

Toda la lógica de red, datos y cola vive en `recsys_core/`; aquí solo hay UI,
caché de llamadas HTTP y presentación.
"""

from __future__ import annotations

import json
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd
import requests
import streamlit as st

from recsys_core.aiaas import status as aiaas_status
from recsys_core.business import simulate_business
from recsys_core.config import API_URL, FEATURE_LABELS, FEATURE_NAMES, LOSSES, OPTIMIZERS
from recsys_core.prescriptive import prescribe_ranked, prescriptions_summary
from recsys_core.model import (
    configure_runtime,
    feature_importances,
    load_model_hot,
    model_fingerprint,
    predict_batch,
)
from recsys_core.data import (
    CATALOGO,
    CATEGORIAS,
    PERFILES,
    build_candidates,
    build_cold_start_candidates,
    cold_start_profile,
    empty_interactions,
    explain_reason,
    format_clp,
    has_history,
    profile_by_id,
)

st.set_page_config(
    page_title="Shopify AI Storefront | RecSys Híbrido",
    page_icon="🛍️",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={"About": "Demo de recomendación híbrida: FastAPI + PyTorch + RabbitMQ."},
)

# ---------------------------------------------------------------------------
# Estilos
# ---------------------------------------------------------------------------
CSS = """
<style>
:root {
  --em: #0f766e; --em-dark: #115e59; --ink: #0f172a; --muted: #475569;
  --line: #e2e8f0; --bg: #f8fafc; --ok: #047857; --warn: #b45309;
  --shadow: 0 8px 24px rgba(15,23,42,.07); --radius: 16px;
}
.block-container { padding-top: 1.1rem; max-width: 1480px; }
[data-testid="stMarkdownContainer"] p { line-height: 1.6; }
[data-testid="stCaptionContainer"] { font-size: .88rem !important; color: var(--muted) !important; line-height: 1.55; }
[data-testid="stMetric"] {
  background: #fff; border: 1px solid var(--line); border-radius: var(--radius);
  padding: 14px 18px; box-shadow: var(--shadow);
}
[data-testid="stMetricLabel"] { font-size: .82rem; color: var(--muted); }
[data-testid="stMetricValue"] { font-size: 1.45rem; color: var(--ink); font-weight: 700; }
[data-testid="stMetricDelta"] { font-size: .78rem; }
.stButton > button { border-radius: 11px !important; min-height: 42px; font-size: .92rem; }

.hero {
  position: relative; overflow: hidden; padding: 1.7rem 2.1rem; border-radius: 22px;
  background: linear-gradient(120deg, #0f172a 0%, #134e4a 55%, #0f766e 100%);
  color: #f8fafc; margin-bottom: .9rem; box-shadow: 0 14px 34px rgba(15,23,42,.18);
}
.hero:after {
  content:""; position:absolute; right:-60px; top:-90px; width:300px; height:300px;
  background: radial-gradient(circle, rgba(52,211,153,.32), transparent 65%);
}
.hero h1 { margin:0; font-size: 1.95rem; letter-spacing:-.025em; line-height:1.2; }
.hero p { margin:.5rem 0 0; color:#dbeafe; font-size:1rem; max-width: 76ch; line-height:1.55; }
.hero .chips { margin-top:1rem; display:flex; gap:.5rem; flex-wrap:wrap; }
.hero .chip {
  background:rgba(255,255,255,.1); border:1px solid rgba(255,255,255,.2);
  border-radius:999px; padding:.32rem .8rem; font-size:.8rem; color:#d1fae5;
}
.chip-live { display:inline-flex; align-items:center; gap:.35rem; border-radius:999px;
  padding:.32rem .8rem; font-size:.8rem; font-weight:600; background:rgba(255,255,255,.12);
  border:1px solid rgba(255,255,255,.2); color:#ecfdf5; }
.chip-live.ok { background:rgba(16,185,129,.22); border-color:rgba(110,231,183,.45); }
.chip-live.warn { background:rgba(245,158,11,.2); border-color:rgba(253,230,138,.45); color:#fef3c7; }

.intro {
  background:var(--bg); border:1px solid var(--line); border-left:4px solid var(--em);
  border-radius:12px; padding:.85rem 1rem; margin:.3rem 0 1rem; font-size:.93rem;
  color:var(--muted); line-height:1.6;
}
.note { font-size:.84rem; color:var(--muted); }
.badge { display:inline-block; border-radius:999px; padding:.22rem .65rem; font-size:.72rem; font-weight:700; }
.badge-top { background:#ecfdf5; color:#065f46; border:1px solid #a7f3d0; }
.badge-cat { background:#f1f5f9; color:#475569; }
.badge-rank { background:#111827; color:#fff; }

.card {
  background:#fff; border:1px solid var(--line); border-radius:var(--radius); padding:1.05rem;
  box-shadow:0 4px 14px rgba(15,23,42,.05); transition:.18s ease; height:100%;
}
.card:hover { transform:translateY(-3px); box-shadow:0 12px 26px rgba(15,23,42,.11); border-color:#5eead4; }
.card-head { display:flex; justify-content:space-between; align-items:center; gap:.5rem; }
.card-title { margin:.6rem 0 .25rem; font-size:1.08rem; font-weight:700; color:var(--ink); line-height:1.3; }
.card-meta { color:var(--muted); font-size:.82rem; }
.card-desc { color:#334155; font-size:.88rem; line-height:1.5; min-height:2.8em; margin:.55rem 0; }
.price { color:#047857; font-weight:700; font-size:1.08rem; }
.emoji {
  font-size:2.2rem; line-height:1; display:inline-flex; align-items:center; justify-content:center;
  width:54px; height:54px; border-radius:14px; background:linear-gradient(135deg,#f8fafc,#e2e8f0);
}
.track { height:8px; background:#e5e7eb; border-radius:999px; overflow:hidden; margin:.65rem 0 .35rem; }
.fill { height:100%; border-radius:999px; background:linear-gradient(90deg,#34d399,#059669); }
.fill.soft { background:linear-gradient(90deg,#93c5fd,#3b82f6); }
.reason { font-size:.82rem; color:#334155; line-height:1.45; }
.stat-line { font-size:.8rem; color:var(--muted); margin-top:.4rem; }

.progress-card { background:#fff; border:1px solid var(--line); border-radius:var(--radius);
  padding:1rem 1.1rem; box-shadow:var(--shadow); margin:1rem 0 1.2rem; }
.progress-head { display:flex; justify-content:space-between; align-items:baseline; gap:1rem; margin-bottom:.7rem; }
.progress-head b { font-size:1rem; color:var(--ink); }
.progress-head span { font-size:.85rem; color:var(--muted); }
.progress-track { height:9px; background:#e2e8f0; border-radius:999px; overflow:hidden; margin-bottom:.85rem; }
.progress-fill { height:100%; border-radius:999px; background:linear-gradient(90deg,#34d399,#0f766e); transition:width .3s ease; }
.progress-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:.6rem; }
.progress-step { display:flex; align-items:center; gap:.55rem; font-size:.85rem; color:var(--muted);
  background:var(--bg); border:1px solid var(--line); border-radius:11px; padding:.55rem .7rem; }
.progress-step.done { color:#065f46; border-color:#a7f3d0; background:#ecfdf5; font-weight:600; }
.progress-step .tick { font-size:1rem; }

.guide-grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:.8rem; margin:.8rem 0 1.2rem; }
.step { background:#fff; border:1px solid var(--line); border-radius:var(--radius); padding:1rem; box-shadow:0 3px 10px rgba(15,23,42,.04); }
.step-num { display:inline-flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:9px;
  background:var(--em); color:#fff; font-weight:700; font-size:.9rem; margin-bottom:.55rem; }
.step-title { font-weight:700; color:var(--ink); font-size:1rem; margin-bottom:.3rem; }
.step-body { font-size:.88rem; color:var(--muted); line-height:1.55; }
.script-card { background:linear-gradient(135deg,#f0fdfa,#eff6ff); border:1px solid #99f6e4;
  border-radius:var(--radius); padding:1rem 1.2rem; margin:.8rem 0; }
.script-card ol { margin:.5rem 0 0 1.2rem; padding:0; color:#334155; font-size:.92rem; line-height:1.7; }

.pipe { display:flex; align-items:stretch; gap:.4rem; flex-wrap:wrap; margin:.8rem 0 1rem; }
.node {
  flex:1 1 180px; background:#fff; border:1px solid var(--line); border-radius:14px;
  padding:.85rem; text-align:center; box-shadow:0 3px 10px rgba(15,23,42,.04);
}
.node b { display:block; color:var(--em); font-size:.9rem; }
.node span { font-size:.78rem; color:var(--muted); line-height:1.45; }
.arrow { align-self:center; color:#10b981; font-size:1.4rem; font-weight:700; }
.live-dot { display:inline-block; width:8px; height:8px; border-radius:50%; background:#10b981; margin-right:6px; box-shadow:0 0 0 4px rgba(16,185,129,.15); }
.live-dot.off { background:#ef4444; box-shadow:0 0 0 4px rgba(239,68,68,.12); }

.layer {
  display:inline-block; background:#f8fafc; border:1px solid #dbeafe; border-radius:10px;
  padding:.42rem .65rem; margin:.22rem; font-size:.8rem; font-family:ui-monospace,monospace;
}
.layer.activation { border-color:#fde68a; background:#fffbeb; }
.heat { border-collapse:collapse; }
.heat td, .heat th { font-family:ui-monospace,monospace; font-size:.75rem; text-align:center; padding:4px 7px; border-radius:4px; }
.heat th { color:var(--muted); font-weight:600; }

@media (max-width: 1100px) {
  .hero h1 { font-size:1.7rem; }
  [data-testid="stMetricValue"] { font-size:1.3rem; }
}
@media (max-width: 780px) {
  [data-testid="stHorizontalBlock"] { flex-wrap: wrap !important; gap:.6rem !important; }
  [data-testid="stColumn"] { flex: 1 1 100% !important; min-width: 100% !important; width: 100% !important; }
  .block-container { padding-left:1.1rem; padding-right:1.1rem; }
  .hero { padding:1.3rem 1.2rem; border-radius:17px; }
  .hero h1 { font-size:1.4rem; }
  .hero p { font-size:.92rem; }
  .pipe { flex-direction:column; }
  .arrow { transform:rotate(90deg); align-self:center; }
  .progress-head { flex-direction:column; gap:.2rem; }
  .heat { display:block; overflow-x:auto; white-space:nowrap; }
  .stButton > button { min-height:44px; font-size:.95rem; }
  [data-testid="stCaptionContainer"] { font-size:.84rem !important; }
  [data-testid="stTabs"] { gap:.15rem; }
  [data-testid="stTabs"] button { font-size:.82rem; padding:.45rem .35rem; white-space:normal; }
}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Estado de sesión
# ---------------------------------------------------------------------------
def init_state() -> None:
    defaults = {
        "interacciones": empty_interactions(),
        "carrito": [],
        "event_log": [],
        "last_api_payload": {},
        "last_api_response": {},
        "last_latency_ms": 0.0,
        "api_error": None,
        "train_result": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_state()
PRODUCTS = {p["id"]: p for p in CATALOGO}

# ---------------------------------------------------------------------------
# Cliente HTTP con cache (evita reconstruir sesiones TCP en cada rerun)
# ---------------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def http_client() -> requests.Session:
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json"})
    return session


def api_request(method: str, path: str, payload: dict[str, Any] | None = None, timeout: float = 3.0):
    try:
        response = http_client().request(method, f"{API_URL}{path}", json=payload, timeout=timeout)
        if response.status_code >= 400:
            return None, f"HTTP {response.status_code}: {response.text[:160]}"
        return response.json(), None
    except Exception as exc:
        return None, str(exc)


@st.cache_data(ttl=5, show_spinner=False)
def cached_health() -> dict[str, Any]:
    data, error = api_request("GET", "/health", timeout=2.0)
    return data or {"status": "error", "error": error}


@st.cache_data(ttl=3, show_spinner=False)
def cached_queue_stats() -> dict[str, Any]:
    data, error = api_request("GET", "/queue/stats", timeout=2.0)
    return data or {"available": False, "messages": 0, "consumers": 0, "error": error}


@st.cache_data(ttl=3, show_spinner=False)
def cached_model_info() -> dict[str, Any]:
    data, error = api_request("GET", "/model/info", timeout=2.0)
    return data or {"error": error}


@st.cache_data(ttl=5, show_spinner=False)
def cached_metrics() -> dict[str, Any]:
    data, error = api_request("GET", "/metrics", timeout=2.0)
    return data or {"error": error}


@st.cache_data(ttl=5, show_spinner=False)
def cached_hybrid_check() -> dict[str, Any]:
    data, error = api_request("GET", "/verify/hybrid", timeout=2.0)
    return data or {"hybrid_ok": False, "error": error}


@st.cache_data(ttl=10, show_spinner=False)
def cached_dashboard(
    user_id: str, candidates_json: str, threshold: float, include_aiaas: bool = False
):
    """Payload completo del dashboard ejecutivo (API v1), cacheado por sesión."""
    payload = {
        "user_id": user_id,
        "candidates": json.loads(candidates_json),
        "threshold": threshold,
        "include_aiaas": include_aiaas,
    }
    started = time.perf_counter()
    data, error = api_request("POST", "/v1/dashboard", payload, timeout=5.0)
    latency = round((time.perf_counter() - started) * 1000, 1)
    return data, latency, error


@st.cache_data(ttl=10, show_spinner=False)
def cached_qa_report() -> dict[str, Any]:
    """Lee la última evidencia de `tests/qa_10_steps.py` (no bloquea si no existe)."""
    path = Path(__file__).resolve().parent / "reports" / "qa_10_steps.json"
    if not path.is_file():
        return {"available": False, "path": str(path)}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        data["available"] = True
        data["path"] = str(path)
        data["modified_at"] = datetime.fromtimestamp(path.stat().st_mtime).strftime(
            "%Y-%m-%d %H:%M:%S"
        )
        return data
    except Exception as exc:  # noqa: BLE001 - la UI nunca debe romperse por un reporte
        return {"available": False, "path": str(path), "error": str(exc)}


@st.cache_data(ttl=15, show_spinner=False)
def cached_recommendations(user_id: str, candidates_json: str, threshold: float):
    """La key incluye el vector de features: cambia solo cuando hay interacción real."""
    started = time.perf_counter()
    payload = {
        "user_id": user_id,
        "candidates": json.loads(candidates_json),
        "threshold": threshold,
    }
    data, error = api_request("POST", "/recommend", payload, timeout=3.0)
    latency = round((time.perf_counter() - started) * 1000, 1)
    if data:
        return data, latency, None
    return {}, latency, error


def invalidate_caches() -> None:
    cached_health.clear()
    cached_model_info.clear()
    cached_metrics.clear()
    cached_recommendations.clear()
    cached_dashboard.clear()
    cached_qa_report.clear()


def local_recommendations(candidates: list[dict[str, Any]], threshold: float = 0.5) -> dict[str, Any]:
    """Modo degradado: si la API cae, la UI infiere con el mismo modelo.

    Garantiza disponibilidad de la demo y mantiene la latencia por debajo del SLO
    aunque el gateway no esté disponible.
    """
    configure_runtime()
    started = time.perf_counter()
    model = load_model_hot()
    vectors = [[c[name] for name in FEATURE_NAMES] for c in candidates]
    probs = predict_batch(model, vectors)
    ranked = [
        {
            "product_id": c["product_id"],
            "purchase_probability": float(p),
            "recommended": bool(p >= threshold),
        }
        for c, p in zip(candidates, probs)
    ]
    ranked.sort(key=lambda r: r["purchase_probability"], reverse=True)
    return {
        "recommendations": ranked,
        "feature_importances": dict(zip(FEATURE_NAMES, feature_importances(model))),
        "model_fingerprint": model_fingerprint(model),
        "inference_ms": round((time.perf_counter() - started) * 1000, 3),
        "degraded": True,
    }


def local_dashboard(candidates: list[dict[str, Any]], threshold: float = 0.5) -> dict[str, Any]:
    """Dashboard de respaldo: misma capa prescriptiva y negocio, sin API.

    Usa exactamente los mismos módulos que el gateway, de modo que las cifras
    del dashboard no cambian de semántica cuando la API no está disponible.
    """
    recommendation = local_recommendations(candidates, threshold)
    context = {
        c["product_id"]: {
            "views": c.get("past_views_product", 0),
            "cart": c.get("past_cart_adds", 0),
            "affinity": c.get("user_category_affinity", 0.0),
            "price_ratio": c.get("price_ratio_user_avg", 1.0),
        }
        for c in candidates
    }
    prescriptions = prescribe_ranked(
        recommendation["recommendations"],
        catalog=CATALOGO,
        context_by_product=context,
        limit=len(recommendation["recommendations"]),
    )
    business = simulate_business(
        recommendation["recommendations"],
        prescriptions,
        recommendation["model_fingerprint"],
        catalog=CATALOGO,
    )
    return {
        "user_id": "USR-9999",
        "threshold": threshold,
        "model_fingerprint": recommendation["model_fingerprint"],
        "recommendations": recommendation["recommendations"],
        "prescriptions": prescriptions,
        "prescription_summary": prescriptions_summary(prescriptions),
        "business": business,
        "quality": {
            "hybrid_ok": False,
            "slo_met": recommendation["inference_ms"] < 200,
            "p95_ms": recommendation["inference_ms"],
            "p99_ms": recommendation["inference_ms"],
            "checks": {},
            "fingerprint": recommendation["model_fingerprint"],
        },
        "bus": {"available": False, "consumers": 0, "messages": 0},
        "aiaas": aiaas_status(),
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "degraded": True,
    }


# ---------------------------------------------------------------------------
# Acciones de la tienda
# ---------------------------------------------------------------------------
def send_event(perfil: dict[str, Any], product: dict[str, Any], event_type: str) -> None:
    inter = st.session_state.interacciones[product["id"]]
    if event_type == "view":
        inter["views"] += 1
    elif event_type == "add_to_cart":
        inter["cart"] += 1
        st.session_state.carrito.append(product["id"])

    payload = {
        "event_id": str(uuid.uuid4())[:8],
        "timestamp": time.time(),
        "user_id": perfil["id"],
        "product_id": product["id"],
        "event_type": event_type,
        "features": [
            perfil["afinidades"][product["categoria"]],
            inter["views"],
            inter["cart"],
            product["pop"],
            round(product["precio"] / perfil["ticket_prom"], 2),
        ],
    }
    started = time.perf_counter()
    data, error = api_request("POST", "/events", payload, timeout=2.0)
    latency = round((time.perf_counter() - started) * 1000, 1)
    queued = bool(data and data.get("status") == "queued")

    st.session_state.event_log.insert(
        0,
        {
            "Hora": datetime.now().strftime("%H:%M:%S"),
            "ID": payload["event_id"],
            "Usuario": perfil["id"],
            "Evento": event_type,
            "Producto": product["id"],
            "Cola": "recsys_events" if queued else "ERROR",
            "Latencia": f"{latency} ms",
            "Estado": "PUBLICADO" if queued else (error or "sin conexión")[:40],
        },
    )
    cached_queue_stats.clear()
    if queued:
        st.toast(
            f"{'🛒 Agregado al carrito' if event_type == 'add_to_cart' else '👁️ Evento de vista'} · {product['nombre']}",
            icon="✅",
        )
    else:
        st.toast(f"No se pudo publicar el evento: {error}", icon="⚠️")


def reset_session() -> None:
    st.session_state.interacciones = empty_interactions()
    st.session_state.carrito = []
    st.session_state.event_log = []
    cached_recommendations.clear()
    st.toast("Sesión reiniciada", icon="🔄")


def on_event(profile_key: str, product_id: str, event_type: str):
    def callback() -> None:
        send_event(PERFILES[st.session_state.get("profile", profile_key)], PRODUCTS[product_id], event_type)

    return callback


# ---------------------------------------------------------------------------
# Componentes visuales
# ---------------------------------------------------------------------------
def render_hero(
    health: dict[str, Any],
    queue: dict[str, Any],
    effective_perfil: dict[str, Any],
    cold_start_used: bool,
    degraded: bool,
    latency_ms: float,
) -> None:
    api_up = health.get("status") == "ok"
    consumers = queue.get("consumers", 0)
    live_chips = [
        f'<span class="chip-live {"ok" if api_up else "warn"}">'
        f'{"●" if api_up else "○"} API {"online" if api_up else "offline"}</span>',
        f'<span class="chip-live {"ok" if consumers else "warn"}">'
        f'🐇 {consumers} consumidor(es)</span>',
        f'<span class="chip-live">🧠 {health.get("model_fingerprint", "n/a")}</span>',
        f'<span class="chip-live {"warn" if degraded else "ok"}">'
        f'⚡ {latency_ms:.1f} ms {"/ local" if degraded else ""}</span>',
    ]
    if cold_start_used:
        live_chips.append('<span class="chip-live warn">🧊 Cold-start activo</span>')
    else:
        live_chips.append(
            f'<span class="chip-live ok">👤 {effective_perfil["id"]}</span>'
        )
    st.markdown(
        f"""
        <div class="hero">
            <h1>🛍️ Shopify AI Storefront</h1>
            <p>Recomendación híbrida en tiempo real: cada clic cambia el contexto, cada evento alimenta el pipeline.
               Explora, interactúa y observa cómo la red neuronal reordena el catálogo.</p>
            <div class="chips">
                <span class="chip">⚡ FastAPI + PyTorch</span>
                <span class="chip">🐇 RabbitMQ async</span>
                <span class="chip">🧠 MLP 5 → 32 → 16 → 1</span>
                <span class="chip">📈 Laboratorio en vivo</span>
                {''.join(live_chips)}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_progress(api_ok: bool, verify: dict[str, Any]) -> None:
    """Checklist dinámico: se actualiza solo con interacciones reales."""
    eventos = st.session_state.event_log
    queued = any(e.get("Cola") == "recsys_events" for e in eventos)
    steps = [
        ("Ver recomendaciones", api_ok),
        ("Registrar una interacción", has_history(st.session_state.interacciones)),
        ("Publicar evento en RabbitMQ", queued),
        ("Verificar pipeline híbrido", verify.get("hybrid_ok", False)),
        ("Entrenar en caliente", st.session_state.train_result is not None),
    ]
    done = sum(flag for _, flag in steps)
    pct = round(done / len(steps) * 100)
    cards = "".join(
        f'<div class="progress-step {"done" if flag else ""}">'
        f'<span class="tick">{"✅" if flag else "⬜"}</span>{label}</div>'
        for label, flag in steps
    )
    st.markdown(
        f"""
        <div class="progress-card">
          <div class="progress-head"><b>🧭 Tu recorrido por la demo</b>
            <span>{done} de {len(steps)} pasos completados · {pct}%</span></div>
          <div class="progress-track"><div class="progress-fill" style="width:{pct}%"></div></div>
          <div class="progress-grid">{cards}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def product_card_html(
    product: dict[str, Any],
    prob: float | None = None,
    reason: str = "",
    rank: int | None = None,
    affinity: float = 0.0,
) -> str:
    badge = (
        f'<span class="badge badge-rank">#{rank} TOP PICK</span>'
        if rank
        else f'<span class="badge badge-cat">{product["categoria"]}</span>'
    )
    prob_block = ""
    if prob is not None:
        pct = max(0.0, min(prob, 1.0)) * 100
        fill = "fill" if prob >= 0.5 else "fill soft"
        prob_block = (
            f'<div class="card-head"><span class="note">P(compra)</span>'
            f'<span class="price">{pct:.1f}%</span></div>'
            f'<div class="track"><div class="{fill}" style="width:{pct:.1f}%"></div></div>'
            f'<div class="reason">💡 {reason}</div>'
        )
    affinity_pct = int(affinity * 100)
    return f"""
    <div class="card">
      <div class="card-head">{badge}<span class="emoji">{product['icono']}</span></div>
      <div class="card-title">{product['nombre']}</div>
      <div class="card-meta">{product['categoria']} · afinidad {affinity_pct}% · popularidad {int(product['pop']*100)}%</div>
      <div class="card-desc">{product['desc']}</div>
      <div class="card-head"><span class="price">{format_clp(product['precio'])} CLP</span>
        <span class="badge badge-cat">{product['id']}</span></div>
      {prob_block}
    </div>
    """


@st.dialog("🔍 Detalle del producto", width="large")
def product_dialog(product_id: str, perfil: dict[str, Any], prob: float | None) -> None:
    product = PRODUCTS[product_id]
    inter = st.session_state.interacciones[product_id]
    left, right = st.columns([1, 2])
    with left:
        st.markdown(
            f'<div class="card" style="text-align:center"><div style="font-size:5rem">{product["icono"]}</div>'
            f'<div class="price">{format_clp(product["precio"])} CLP</div>'
            f'<span class="badge badge-cat">{product["categoria"]} · {product["id"]}</span></div>',
            unsafe_allow_html=True,
        )
    with right:
        st.subheader(product["nombre"])
        st.write(product["desc"])
        st.markdown("**Especificaciones:** " + " · ".join(product["specs"]))
        st.caption(f"Vistas en sesión: {inter['views']} · Carrito: {inter['cart']}")
        if prob is not None:
            st.metric("Probabilidad estimada de compra", f"{prob * 100:.1f}%")
        features = {
            FEATURE_LABELS[0]: perfil["afinidades"][product["categoria"]],
            FEATURE_LABELS[1]: inter["views"],
            FEATURE_LABELS[2]: inter["cart"],
            FEATURE_LABELS[3]: product["pop"],
            FEATURE_LABELS[4]: round(product["precio"] / perfil["ticket_prom"], 2),
        }
        st.markdown("**Vector de 5 features enviado al modelo**")
        st.dataframe(
            pd.DataFrame([features]).T.rename(columns={0: "Valor"}),
            width="stretch",
        )
        b1, b2 = st.columns(2)
        b1.button(
            "👁️ Registrar vista",
            key=f"dlg_view_{product_id}",
            width="stretch",
            on_click=on_event(perfil["id"], product_id, "view"),
        )
        b2.button(
            "🛒 Agregar al carrito",
            key=f"dlg_cart_{product_id}",
            type="primary",
            width="stretch",
            on_click=on_event(perfil["id"], product_id, "add_to_cart"),
        )


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🎛️ Consola de demo")
    profile_name = st.selectbox(
        "Perfil de comprador",
        list(PERFILES.keys()),
        key="profile",
        help="Cambiar de perfil cambia afinidades y ticket promedio usados por el modelo.",
    )
    perfil = PERFILES[profile_name]
    st.caption(
        f"ID `{perfil['id']}` · Ticket **{format_clp(perfil['ticket_prom'])} CLP**"
    )

    st.button("🔄 Reiniciar sesión y carrito", width="stretch", on_click=reset_session)

    st.divider()
    st.markdown(f"### 🛒 Carrito ({len(st.session_state.carrito)})")
    if st.session_state.carrito:
        total = sum(PRODUCTS[pid]["precio"] for pid in st.session_state.carrito)
        for pid in st.session_state.carrito[-6:]:
            item = PRODUCTS[pid]
            c1, c2 = st.columns([5, 1])
            c1.caption(f"{item['icono']} {item['nombre']} · {format_clp(item['precio'])}")
            c2.button(
                "✕",
                key=f"remove_{pid}_{st.session_state.carrito.count(pid)}",
                help="Quitar del carrito",
                on_click=lambda p=pid: st.session_state.carrito.remove(p),
            )
        st.metric("Total", f"{format_clp(total)} CLP")
    else:
        st.caption("Agrega productos para ver cómo reacciona el ranking.")

    st.divider()
    health = cached_health()
    queue = cached_queue_stats()
    st.markdown("### 🔌 Estado del pipeline")
    api_up = health.get("status") == "ok"
    st.markdown(
        f'<span class="live-dot {"off" if not api_up else ""}"></span>'
        f'**FastAPI:** {"online" if api_up else "offline"}',
        unsafe_allow_html=True,
    )
    st.markdown(
        f'<span class="live-dot {"off" if not health.get("model_loaded") else ""}"></span>'
        f'**PyTorch:** {"cargado" if health.get("model_loaded") else "sin modelo"}',
        unsafe_allow_html=True,
    )
    mq_up = queue.get("available", False)
    st.markdown(
        f'<span class="live-dot {"off" if not mq_up else ""}"></span>'
        f'**RabbitMQ:** {"online" if mq_up else "offline"}',
        unsafe_allow_html=True,
    )
    st.caption(f"Fingerprint: `{health.get('model_fingerprint', 'n/a')}`")


# ---------------------------------------------------------------------------
# Request de recomendación (cacheado por vector de features)
# ---------------------------------------------------------------------------
threshold = st.session_state.get("threshold_live", 0.5)

# Cold-start automático: si el usuario no es reconocido o no hay historial en
# la sesión, se infiere con el perfil neutro y candidatos sin interacciones.
known_profile = profile_by_id(perfil["id"])
cold_start_used = known_profile is None or not has_history(st.session_state.interacciones)
cold_start_reason = (
    "usuario no reconocido" if known_profile is None else "sin historial en la sesión"
)
effective_perfil = cold_start_profile() if cold_start_used else perfil
candidates = (
    build_cold_start_candidates()
    if cold_start_used
    else build_candidates(perfil, st.session_state.interacciones)
)
candidates_json = json.dumps(candidates, sort_keys=True)
recommendations, latency_ms, api_error = cached_recommendations(
    effective_perfil["id"], candidates_json, threshold
)
degraded = False
if api_error or not recommendations:
    recommendations = local_recommendations(candidates, threshold)
    latency_ms = float(recommendations["inference_ms"])
    degraded = True

st.session_state.last_api_payload = {
    "user_id": effective_perfil["id"],
    "candidates": candidates,
    "threshold": threshold,
}
st.session_state.last_api_response = recommendations
st.session_state.last_latency_ms = latency_ms
st.session_state.api_error = api_error
rec_map = {
    r["product_id"]: r
    for r in recommendations.get("recommendations", [])
}
api_ok = bool(recommendations)
verify = cached_hybrid_check()

render_hero(health, queue, effective_perfil, cold_start_used, degraded, latency_ms)

with st.expander("🚀 Instrucciones rápidas — empieza aquí", expanded=False):
    st.markdown(
        """
        1. **Observa** el ranking de la pestaña *Tienda inteligente*: muestra `P(compra)` y la razón de cada producto.
        2. **Haz clic** en 👁️ Ver o 🛒 Agregar. Eso cambia las features de sesión y el ranking se recalcula.
        3. **Cambia de perfil** en la barra lateral, o reinicia la sesión para ver el *cold-start* automático.
        4. **Abre** *Pipeline & eventos* para seguir el evento en RabbitMQ y verificar el sistema híbrido.
        5. **Experimenta** en *Laboratorio de la red*: umbral de decisión y entrenamiento en caliente.
        6. **Lee** *Guía y presentación* si necesitas el guion, los conceptos o la resolución de problemas.
        7. **Cierra** en *Dashboard ejecutivo*: GMV, embudo, prescripciones, salud del bus y QA de 10 pasos.
        """
    )

render_progress(api_ok, verify)

# ---------------------------------------------------------------------------
# KPIs
# ---------------------------------------------------------------------------
k1, k2, k3, k4 = st.columns(4)
k1.metric(
    "Cliente activo",
    effective_perfil["id"],
    "cold-start" if cold_start_used else profile_name.split(" ")[0],
)
cart_total = sum(PRODUCTS[pid]["precio"] for pid in st.session_state.carrito)
k2.metric("Productos en carrito", len(st.session_state.carrito), format_clp(cart_total) + " CLP")
metrics_live = cached_metrics()
if degraded and cold_start_used:
    latency_detail = "cold-start + local"
elif degraded:
    latency_detail = "modo local (API caída)"
elif cold_start_used:
    latency_detail = "cold-start"
else:
    latency_detail = f"p95 {metrics_live.get('p95_ms', 'n/a')} ms"
k3.metric("Latencia inferencia", f"{latency_ms:.1f} ms", latency_detail)
k4.metric("Eventos publicados", len(st.session_state.event_log), f"cola: {queue.get('messages', 0)}")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "🛍️ Tienda inteligente",
        "📡 Pipeline & eventos",
        "🧠 Laboratorio de la red",
        "🎓 Guía y presentación",
        "📊 Dashboard ejecutivo",
    ]
)

# ===========================================================================
# TAB 1 — TIENDA
# ===========================================================================
with tab1:
    st.subheader("✨ Recomendaciones en vivo")
    st.markdown(
        '<div class="intro">El modelo ordena los 6 productos con una red neuronal de 5 entradas. '
        'Cada tarjeta muestra la probabilidad estimada de compra y <b>por qué</b> aparece ahí. '
        'Interactúa con el catálogo y verás cómo el ranking cambia al instante.</div>',
        unsafe_allow_html=True,
    )
    if api_ok:
        st.caption(
            f"Ranking calculado con pesos `{recommendations.get('model_fingerprint', 'n/a')}` "
            f"· umbral {threshold:.2f} · {latency_ms:.1f} ms"
            + (" · **modo degradado: inferencia local**" if degraded else "")
        )
        if cold_start_used:
            st.caption(
                f"🧊 **Cold-start automático** ({cold_start_reason}): se usa el perfil "
                f"`{effective_perfil['id']}` con afinidades neutras hasta registrar una interacción."
            )
        cols = st.columns(3)
        for idx, rec in enumerate(recommendations["recommendations"][:3], start=1):
            product = PRODUCTS[rec["product_id"]]
            prob = rec["purchase_probability"]
            inter = st.session_state.interacciones[product["id"]]
            aff = effective_perfil["afinidades"][product["categoria"]]
            reason = explain_reason(
                product, inter, aff, product["precio"] / effective_perfil["ticket_prom"]
            )
            with cols[idx - 1]:
                st.markdown(
                    product_card_html(product, prob, reason, rank=idx, affinity=aff),
                    unsafe_allow_html=True,
                )
                b1, b2 = st.columns([3, 2])
                b1.button(
                    "🛒 Agregar",
                    key=f"top_cart_{product['id']}",
                    type="primary",
                    width="stretch",
                    on_click=on_event(perfil["id"], product["id"], "add_to_cart"),
                )
                b2.button(
                    "🔍 Detalle",
                    key=f"top_detail_{product['id']}",
                    width="stretch",
                    on_click=lambda p=product["id"]: product_dialog(p, effective_perfil, rec_map.get(p, {}).get("purchase_probability")),
                )
    else:
        st.warning(
            f"No se pudo consultar `POST /recommend` ({api_error}). "
            "Inicia la API con `python -m uvicorn api:app --port 8000`."
        )

    st.divider()
    st.subheader("📦 Catálogo completo")
    search_col, cat_col, sort_col = st.columns([3, 2, 2])
    query = search_col.text_input("Buscar", placeholder="Nombre, SKU o categoría…", key="search")
    category = cat_col.selectbox("Categoría", CATEGORIAS, key="category")
    sort_mode = sort_col.selectbox(
        "Ordenar por",
        ["Relevancia IA", "Precio: menor a mayor", "Precio: mayor a menor", "Popularidad"],
        key="sort_mode",
    )

    filtrados = [
        p
        for p in CATALOGO
        if (category == "Todas" or p["categoria"] == category)
        and query.strip().lower() in f"{p['nombre']} {p['id']} {p['categoria']}".lower()
    ]
    if sort_mode == "Precio: menor a mayor":
        filtrados.sort(key=lambda p: p["precio"])
    elif sort_mode == "Precio: mayor a menor":
        filtrados.sort(key=lambda p: -p["precio"])
    elif sort_mode == "Popularidad":
        filtrados.sort(key=lambda p: -p["pop"])
    elif api_ok:
        filtrados.sort(key=lambda p: -rec_map.get(p["id"], {}).get("purchase_probability", 0))

    if not filtrados:
        st.info("No hay productos que coincidan con la búsqueda.")
    for row_start in range(0, len(filtrados), 3):
        cols = st.columns(3)
        for col, product in zip(cols, filtrados[row_start : row_start + 3]):
            inter = st.session_state.interacciones[product["id"]]
            rec = rec_map.get(product["id"])
            aff = effective_perfil["afinidades"][product["categoria"]]
            reason = explain_reason(
                product, inter, aff, product["precio"] / effective_perfil["ticket_prom"]
            )
            with col:
                st.markdown(
                    product_card_html(
                        product,
                        rec["purchase_probability"] if rec else None,
                        reason,
                        affinity=aff,
                    ),
                    unsafe_allow_html=True,
                )
                st.caption(f"👁️ {inter['views']} vistas · 🛒 {inter['cart']} agregados")
                b1, b2, b3 = st.columns(3)
                b1.button(
                    "🔍",
                    key=f"detail_{product['id']}",
                    help="Ver detalle y features",
                    width="stretch",
                    on_click=lambda p=product["id"]: product_dialog(p, effective_perfil, rec_map.get(p, {}).get("purchase_probability")),
                )
                b2.button(
                    "👁️ Ver",
                    key=f"view_{product['id']}",
                    width="stretch",
                    on_click=on_event(perfil["id"], product["id"], "view"),
                )
                b3.button(
                    "🛒",
                    key=f"cart_{product['id']}",
                    help="Agregar al carrito",
                    width="stretch",
                    on_click=on_event(perfil["id"], product["id"], "add_to_cart"),
                )

# ===========================================================================
# TAB 2 — PIPELINE
# ===========================================================================
with tab2:
    st.subheader("📡 Arquitectura en vivo")
    st.markdown(
        '<div class="intro">Aquí se separan dos caminos: la <b>respuesta inmediata</b> que ve el cliente '
        '(Streamlit → FastAPI → PyTorch) y el <b>proceso asíncrono</b> que deja huella '
        '(RabbitMQ → worker → telemetría). Publica un evento y comprueba ambos.</div>',
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="pipe">
          <div class="node"><b>🛍️ Streamlit</b><span>Interacción del usuario<br>features de sesión</span></div>
          <div class="arrow">➜</div>
          <div class="node"><b>⚡ FastAPI</b><span>Validación Pydantic<br>inferencia síncrona</span></div>
          <div class="arrow">➜</div>
          <div class="node"><b>🐇 RabbitMQ</b><span>Cola durable<br>recsys_events</span></div>
          <div class="arrow">➜</div>
          <div class="node"><b>🧠 Worker PyTorch</b><span>ACK/NACK<br>reintentos automáticos</span></div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Mensajes en cola", queue.get("messages", 0))
    q2.metric("Consumidores activos", queue.get("consumers", 0))
    q3.metric("Uptime API", f"{health.get('uptime_seconds', 0):.0f} s")
    q4.metric("Eventos de esta sesión", len(st.session_state.event_log))

    st.divider()
    st.markdown("#### ✅ Verificación del sistema híbrido y SLO")
    if "checks" in verify:
        status_col, latency_col = st.columns([3, 2])
        with status_col:
            for name, passed in verify["checks"].items():
                st.markdown(
                    f'<span class="live-dot {"off" if not passed else ""}"></span>'
                    f'{"✅" if passed else "❌"} {name.replace("_", " ")}',
                    unsafe_allow_html=True,
                )
        with latency_col:
            st.metric("p95 / objetivo", f"{verify['latency']['p95_ms']} ms", "< 200 ms")
            st.caption(f"RPS: {verify['latency']['rps_60s']} · p99: {verify['latency']['p99_ms']} ms")
            if verify["hybrid_ok"]:
                st.success("Sistema híbrido operativo")
            else:
                st.warning("Faltan condiciones: revisa que el worker esté conectado y publica un evento.")
    else:
        st.caption(f"No se pudo verificar: {verify.get('error')}")

    if st.button(
        "⚡ Simular ráfaga de 5 eventos",
        type="primary",
        on_click=lambda: [
            send_event(PERFILES[st.session_state["profile"]], PRODUCTS[p["id"]], "view")
            for p in CATALOGO[:5]
        ],
    ):
        pass

    st.markdown("#### 📜 Historial de eventos")
    if st.session_state.event_log:
        st.dataframe(
            pd.DataFrame(st.session_state.event_log),
            width="stretch",
            hide_index=True,
            height=280,
            column_config={"ID": st.column_config.TextColumn("ID", width="small")},
        )
    else:
        st.caption("Aún no hay eventos. Haz clic en un producto en la pestaña Tienda.")

    st.divider()
    st.markdown("#### 🔍 Contrato de la API")
    j1, j2 = st.columns(2)
    with j1:
        st.caption("Request → POST /recommend")
        st.json(st.session_state.last_api_payload)
    with j2:
        st.caption("Response ← PyTorch (`model.pth`)")
        st.json(st.session_state.last_api_response)

# ===========================================================================
# TAB 3 — LABORATORIO
# ===========================================================================
with tab3:
    st.subheader("🧠 Laboratorio de la red neuronal")
    st.markdown(
        '<div class="intro">Esta es la misma red que produce el ranking: <b>5 features → 32 → 16 → 1</b>. '
        'Puedes inspeccionar sus pesos, entender la importancia de cada variable, mover el umbral de decisión '
        'y reentrenarla sin reiniciar la API.</div>',
        unsafe_allow_html=True,
    )
    info = cached_model_info()
    if "error" in info:
        st.warning(f"No se pudo leer `/model/info`: {info['error']}")
    else:
        st.caption(
            f"Artefacto: `{info['artifact']['path']}` · fingerprint `{info['fingerprint']}` "
            f"· {info['weights']['total_params']} parámetros entrenables"
        )

        st.markdown("**Topología en ejecución**")
        layer_chips = []
        for layer in info["architecture"]["layers"]:
            css_class = "layer activation" if layer.get("activation") else "layer"
            detail = ""
            if "in" in layer:
                detail = " {}→{}".format(layer["in"], layer["out"])
            if "p" in layer:
                detail += " p={}".format(layer["p"])
            layer_chips.append(
                '<span class="{}">{}{}</span>'.format(
                    css_class, layer["type"], detail
                )
            )
        st.markdown("".join(layer_chips), unsafe_allow_html=True)

        imp_col, stats_col = st.columns([1, 1])
        with imp_col:
            st.markdown("**Importancia relativa de features**")
            imp = info["feature_importances"]
            st.bar_chart(
                pd.DataFrame(
                    {"Importancia": [imp[name] for name in FEATURE_NAMES]},
                    index=FEATURE_LABELS,
                ),
                horizontal=True,
                height=240,
            )
        with stats_col:
            st.markdown("**Estadísticas de pesos por capa**")
            layers = info["weights"]["layers"]
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Capa": layer["name"],
                            "Forma": str(layer["shape"]),
                            "Media": layer["weight_mean"],
                            "Std": layer["weight_std"],
                            "Min": layer["weight_min"],
                            "Max": layer["weight_max"],
                        }
                        for layer in layers
                    ]
                ).set_index("Capa"),
                width="stretch",
            )
            st.caption(
                f"Optimizador registrado: **{info['training']['optimizer']}** · "
                f"lr **{info['training']['learning_rate']}** · loss **{info['training']['loss']}**"
            )

        with st.expander("🔬 Inspector de pesos (mapa de calor)"):
            first = next(layer for layer in layers if layer["name"] == "Linear_0")
            weights = first["weights"]
            max_abs = max(abs(float(v)) for row in weights for v in row) or 1.0
            header = "".join(f"<th>{label[:9]}</th>" for label in FEATURE_LABELS)
            rows = []
            for neuron, row in enumerate(weights[:12]):
                cells = []
                for value in row:
                    alpha = min(abs(float(value)) / max_abs, 1.0) * 0.85 + 0.08
                    color = "16,185,129" if value >= 0 else "239,68,68"
                    cells.append(
                        f'<td style="background:rgba({color},{alpha:.2f});color:#111">{float(value):+.2f}</td>'
                    )
                rows.append(f"<tr><th>N{neuron:02d}</th>{''.join(cells)}</tr>")
            st.markdown(
                f'<table class="heat"><tr><th></th>{header}</tr>{"".join(rows)}</table>',
                unsafe_allow_html=True,
            )
            st.caption("Verde = peso positivo · Rojo = peso negativo · intensidad = magnitud")
            selected_layer = st.selectbox("Ver capa completa", [l["name"] for l in layers])
            layer_obj = next(l for l in layers if l["name"] == selected_layer)
            st.dataframe(
                pd.DataFrame(
                    layer_obj["weights"],
                    columns=[f"w{i}" for i in range(len(layer_obj["weights"][0]))],
                ),
                width="stretch",
                height=240,
            )

        st.divider()
        st.markdown("### ⚙️ Entrenamiento en caliente")
        st.caption(
            "Entrena una copia de los pesos actuales con el optimizador y la función de pérdida elegidos. "
            "Puedes aplicar los pesos al modelo en vivo sin reiniciar la API."
        )
        with st.container(border=True):
            c1, c2, c3 = st.columns(3)
            optimizer = c1.selectbox("Optimizador", OPTIMIZERS, index=OPTIMIZERS.index(info["training"]["optimizer"]) if info["training"]["optimizer"] in OPTIMIZERS else 0)
            lr = c2.slider("Learning rate", 0.0001, 0.05, 0.01, 0.0001, format="%.4f")
            loss_fn = c3.selectbox("Función de pérdida", LOSSES)
            c4, c5, c6 = st.columns(3)
            epochs = c4.slider("Épocas", 5, 100, 25, 5)
            batch_size = c5.selectbox("Batch size", [16, 32, 64, 128], index=1)
            seed = c6.number_input("Semilla", 0, 9999, 42)
            c7, c8, c9 = st.columns(3)
            use_csv = c7.checkbox("Usar train.csv", help="Requiere un CSV con las 5 features y 'purchased'.")
            apply_weights = c8.checkbox("Aplicar pesos al modelo en vivo", value=True)
            persist = c9.checkbox(
                "Guardar en model.pth",
                help="Aplicar pesos siempre guarda el artefacto para que todos los workers vean el cambio.",
            )

            if st.button("▶ Entrenar red neuronal", type="primary", width="stretch"):
                payload = {
                    "epochs": epochs,
                    "learning_rate": lr,
                    "optimizer": optimizer,
                    "loss": loss_fn,
                    "batch_size": batch_size,
                    "seed": seed,
                    "use_csv": use_csv,
                    "apply_weights": apply_weights,
                    "persist": persist or apply_weights,
                }
                with st.spinner(f"Entrenando {epochs} épocas con {optimizer}…"):
                    result, error = api_request("POST", "/model/train", payload, timeout=30)
                if result:
                    st.session_state.train_result = result
                    invalidate_caches()
                    st.toast("Entrenamiento completado", icon="🧠")
                    if apply_weights:
                        st.rerun()
                else:
                    st.error(f"Error al entrenar: {error}")

        result = st.session_state.train_result
        if result:
            st.markdown("#### 📈 Resultado del entrenamiento")
            hist = pd.DataFrame(result["history"]).set_index("epoch")
            g1, g2 = st.columns(2)
            with g1:
                st.caption("Pérdida (train vs validación)")
                st.line_chart(hist[["train_loss", "val_loss"]], height=220)
            with g2:
                st.caption("Accuracy (train vs validación)")
                st.line_chart(hist[["train_acc", "val_acc"]], height=220)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Dataset", result["source"].split(" ")[0])
            m2.metric("Duración", f"{result['duration_ms']:.0f} ms")
            m3.metric("Loss validación", f"{result['final']['val_loss']:.4f}")
            m4.metric("Accuracy validación", f"{result['final']['val_acc']*100:.1f}%")
            st.caption(
                f"Δ pesos medio: `{result['weight_delta']}` · fingerprint "
                f"`{result['fingerprint_before']}` → `{result['fingerprint_after']}` · "
                f"aplicado: **{result['applied']}** · persistido: **{result['persisted']}**"
            )
            st.markdown("**Importancias antes / después**")
            st.dataframe(
                pd.DataFrame(
                    {
                        "Feature": FEATURE_LABELS,
                        "Antes": [result["weights_before"][name] for name in FEATURE_NAMES],
                        "Después": [result["weights_after"][name] for name in FEATURE_NAMES],
                    }
                ).set_index("Feature"),
                width="stretch",
            )

        st.divider()
        st.markdown("### 🎚️ Simulador de umbral de decisión")
        live_threshold = st.slider(
            "Umbral de recomendación",
            0.05,
            0.95,
            threshold,
            0.05,
            key="threshold_live",
            help="Cambia qué predicciones se consideran recomendadas (no reentrena).",
        )
        if api_ok:
            aprobados = [r for r in recommendations["recommendations"] if r["purchase_probability"] >= live_threshold]
            st.write(f"**{len(aprobados)} de {len(recommendations['recommendations'])}** productos superan el umbral.")
            st.dataframe(
                pd.DataFrame(
                    [
                        {
                            "Producto": PRODUCTS[r["product_id"]]["nombre"],
                            "Probabilidad": f"{r['purchase_probability']*100:.1f}%",
                            "Recomendado": "✅" if r["purchase_probability"] >= live_threshold else "—",
                        }
                        for r in recommendations["recommendations"]
                    ]
                ),
                width="stretch",
                hide_index=True,
            )

        if st.button("↩ Restaurar pesos desde model.pth", width="stretch"):
            with st.spinner("Restaurando…"):
                data, error = api_request("POST", "/model/reset", {}, timeout=10)
            if data:
                invalidate_caches()
                st.session_state.train_result = None
                st.toast(f"Pesos restaurados: `{data['fingerprint']}`", icon="↩")
                st.rerun()
            else:
                st.error(f"No se pudo restaurar: {error}")

# ===========================================================================
# TAB 4 — GUÍA, PRESENTACIÓN Y EXPLICACIÓN
# ===========================================================================
with tab4:
    st.subheader("🎓 Guía, presentación y explicación")
    st.markdown(
        '<div class="intro">Esta pestaña convierte la demo en una narrativa: primero qué hacer, '
        'después qué decir al presentarla y finalmente qué está ocurriendo entre bastidores. '
        'El recorrido de arriba se actualiza solo a medida que interactúas.</div>',
        unsafe_allow_html=True,
    )

    st.markdown("### 🧭 Instrucciones paso a paso")
    guia = [
        ("Elige un escenario", "Selecciona un perfil en la barra lateral o reinicia la sesión para caer en cold-start."),
        ("Lee el ranking", "Las tres primeras tarjetas son las recomendaciones; el porcentaje es P(compra)."),
        ("Interactúa", "Registra una vista o agrega al carrito. Las features cambian y el ranking se reordena."),
        ("Sigue el evento", "En Pipeline & eventos verás el mensaje publicado y el worker ejecutando inferencia."),
        ("Experimenta", "Mueve el umbral, inspecciona importancias o entrena la red en caliente."),
        ("Verifica", "El check hybrid_ok y el SLO de latencia confirman que todo el sistema está operativo."),
        ("Mide el negocio", "El Dashboard ejecutivo traduce P(compra) en acciones, GMV, embudo y evidencia QA."),
    ]
    pasos_html = "".join(
        f'<div class="step"><div class="step-num">{i}</div>'
        f'<div class="step-title">{title}</div><div class="step-body">{body}</div></div>'
        for i, (title, body) in enumerate(guia, start=1)
    )
    st.markdown(f'<div class="guide-grid">{pasos_html}</div>', unsafe_allow_html=True)

    st.markdown("### 🎬 Guion de presentación (3 minutos)")
    st.markdown(
        """
        <div class="script-card">
        <ol>
          <li><b>Engancha (30 s):</b> “Vamos a ver una tienda que recomienda en tiempo real y explica por qué”.</li>
          <li><b>Muestra el ranking (40 s):</b> señala el top 3, el P(compra) y la razón de cada tarjeta.</li>
          <li><b>Crea el cambio (40 s):</b> haz clic en 👁️ Ver o 🛒 Agregar y observa cómo se reordena el catálogo.</li>
          <li><b>Revela la red (40 s):</b> abre el laboratorio y muestra las 5 features, las importancias y la topología.</li>
          <li><b>Cuenta el backend (30 s):</b> abre Pipeline & eventos: API síncrona + RabbitMQ + worker con ACK/NACK.</li>
          <li><b>Cierra con calidez (20 s):</b> reinicia la sesión y muestra el cold-start automático sin historial.</li>
        </ol>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if verify.get("hybrid_ok"):
        st.success("Estado actual: sistema híbrido operativo · lista para presentar.")
    else:
        st.warning(
            "Estado actual: faltan condiciones del pipeline. Publica un evento y espera al worker "
            "antes de presentar."
        )

    st.markdown("### 🧩 Cómo funciona (explicación)")
    with st.expander("1️⃣ Ruta síncrona — por qué la respuesta es inmediata", expanded=True):
        st.markdown(
            "El navegador envía las 5 features al endpoint `POST /recommend`. FastAPI valida el payload "
            "con Pydantic, PyTorch calcula las probabilidades en un solo batch y devuelve el top 3 "
            "junto con las importancias. No hay base de datos ni llamadas externas en este camino: "
            "por eso el p95 se mantiene muy por debajo de 200 ms."
        )
        st.caption(
            f"Latencia de tu última consulta: **{st.session_state.last_latency_ms:.1f} ms** · "
            f"modo: **{'local' if degraded else 'API'}** · pesos `{recommendations.get('model_fingerprint', 'n/a')}`"
        )

    with st.expander("2️⃣ Ruta asíncrona — qué pasa después del clic"):
        st.markdown(
            "Cada interacción publica un evento durable en la cola `recsys_events` de RabbitMQ. "
            "Un worker lo consume, ejecuta inferencia con PyTorch y confirma con ACK (o NACK si falla). "
            "El heartbeat se escribe de forma atómica para que todos los workers de la API vean el mismo estado. "
            "Así la respuesta al usuario nunca espera al procesamiento pesado."
        )
        st.caption(
            f"Mensajes en cola: **{queue.get('messages', 0)}** · consumidores: **{queue.get('consumers', 0)}** · "
            f"eventos de sesión: **{len(st.session_state.event_log)}**"
        )

    with st.expander("3️⃣ Las 5 features que ve la red"):
        st.dataframe(
            pd.DataFrame(
                [
                    {"Feature": label, "Qué mide": descripcion}
                    for label, descripcion in zip(
                        FEATURE_LABELS,
                        [
                            "Afinidad del perfil con la categoría del producto (0–1).",
                            "Cuántas veces viste ese producto en la sesión.",
                            "Cuántas veces lo agregaste al carrito.",
                            "Popularidad histórica del producto (0–1).",
                            "Precio del producto dividido por el ticket promedio del perfil.",
                        ],
                    )
                ]
            ).set_index("Feature"),
            width="stretch",
        )
        st.caption("La red es un MLP 5 → 32 → 16 → 1 con activación ReLU y salida sigmoid: devuelve P(compra).")

    with st.expander("4️⃣ Cold-start y degradación elegante"):
        st.markdown(
            "Cuando no hay historial o el usuario no es reconocido, la UI usa el perfil neutro `USR-9999` "
            "(afinidades 0.35 y ceros en vistas/carrito) para poder recomendar igualmente. "
            "Si la API no responde, Streamlit ejecuta el mismo modelo en local y lo indica en el KPI de latencia. "
            "La demo nunca se queda sin recomendaciones."
        )
        st.caption(f"Modo actual: **{'cold-start' if cold_start_used else 'perfil conocido'}** ({cold_start_reason}).")

    with st.expander("5️⃣ Alta disponibilidad y hot-reload"):
        st.markdown(
            "Hay 2 workers de API y 2 consumidores del worker, con healthchecks y reinicio automático. "
            "Si entrenas y guardas `model/model.pth`, todos los procesos detectan el cambio por mtime y "
            "recargan los mismos pesos sin reinicio. El fingerprint compartido permite comprobarlo en vivo."
        )

    st.markdown("### 📚 Glosario rápido")
    st.dataframe(
        pd.DataFrame(
            [
                {"Término": "P(compra)", "Significado": "Probabilidad de que el usuario compre el producto; ordena el ranking."},
                {"Término": "Importancia", "Significado": "Peso relativo de cada feature en la decisión del modelo."},
                {"Término": "Cold-start", "Significado": "Sin historial: se recomienda con un perfil neutro."},
                {"Término": "ACK / NACK", "Significado": "Confirmación o reproceso de un evento en RabbitMQ."},
                {"Término": "Hot-reload", "Significado": "Recarga de pesos detectando cambios en el archivo del modelo."},
                {"Término": "SLO", "Significado": "Objetivo de servicio: p95 < 200 ms en /recommend."},
            ]
        ).set_index("Término"),
        width="stretch",
    )

    st.markdown("### 🛠️ Si algo falla")
    st.markdown(
        """
        - **Sin recomendaciones ni API:** la UI calcula en local; revisa `python -m uvicorn api:app --port 8014`.
        - **RabbitMQ offline:** el evento se marca `ERROR`, pero la interacción local se conserva.
        - **Pocos consumidores:** reinicia el worker (`python worker.py`) y vuelve a publicar un evento.
        - **Latencia alta:** consulta `GET /metrics` y evita entrenar durante la prueba de carga.
        - **Pesos distintos entre workers:** usa `POST /model/reset` para volver al artefacto base.
        """
    )

# ===========================================================================
# TAB 5 — DASHBOARD EJECUTIVO
# ===========================================================================
with tab5:
    st.subheader("📊 Dashboard ejecutivo")
    st.markdown(
        '<div class="intro">Vista de negocio sobre el mismo modelo: la red produce '
        '<b>P(compra)</b> (predictivo), la política determinista decide la '
        '<b>siguiente mejor acción</b> (prescriptivo) y aquí se agregan GMV, embudo, '
        'SLO, bus y evidencia de QA. Si la API no responde, el dashboard se calcula '
        'en local con los mismos módulos.</div>',
        unsafe_allow_html=True,
    )

    dash_controls = st.columns([2, 1])
    include_aiaas = dash_controls[0].toggle(
        "Consultar AIaaS para la mejor acción",
        value=False,
        help="Opt-in. Si no hay proveedor configurado, se usa el fallback local determinista.",
    )
    if dash_controls[1].button("🔄 Actualizar dashboard", width="stretch"):
        cached_dashboard.clear()
        cached_qa_report.clear()
        st.rerun()

    dashboard, dash_latency, dash_error = cached_dashboard(
        effective_perfil["id"], candidates_json, threshold, include_aiaas
    )
    dash_degraded = False
    if dash_error or not dashboard:
        dashboard = local_dashboard(candidates, threshold)
        dash_degraded = True

    business = dashboard.get("business", {})
    quality = dashboard.get("quality", {})
    bus = dashboard.get("bus", queue)
    aiaas = dashboard.get("aiaas", {})
    prescriptions = dashboard.get("prescriptions", [])
    summary = dashboard.get("prescription_summary", {})

    st.caption(
        f"Usuario `{dashboard.get('user_id', effective_perfil['id'])}` · "
        f"fingerprint `{dashboard.get('model_fingerprint', 'n/a')}` · "
        f"generado {dashboard.get('generated_at', 'n/a')} · "
        f"{dash_latency:.1f} ms"
        + (" · **modo local (API caída)**" if dash_degraded else "")
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric(
        "GMV simulado",
        business.get("gmv_label", "n/a"),
        f"{business.get('relative_lift_pct', 0)}% uplift",
    )
    m2.metric(
        "Ingreso incremental",
        business.get("incremental_revenue_label", "n/a"),
        f"ROI {business.get('roi', 0)}x",
    )
    m3.metric(
        "Conversión",
        f"{business.get('conversion_rate', 0)}%",
        f"base {business.get('baseline_conversion_rate', 0)}%",
    )
    m4.metric(
        "p-value",
        business.get("p_value_label", f"{business.get('p_value', 1):.4f}"),
        "significativo" if business.get("statistically_significant") else "no significativo",
    )

    q1, q2, q3, q4 = st.columns(4)
    q1.metric(
        "Sistema híbrido",
        "OK" if quality.get("hybrid_ok") else "revisar",
        f"SLO {'OK' if quality.get('slo_met') else 'fuera'}",
    )
    q2.metric("p95 servidor", f"{quality.get('p95_ms', 0)} ms", "objetivo < 200 ms")
    q3.metric(
        "Bus RabbitMQ",
        "online" if bus.get("available") else "offline",
        f"{bus.get('consumers', 0)} consumidor(es)",
    )
    q4.metric(
        "AIaaS",
        aiaas.get("mode", "n/a"),
        f"timeout {aiaas.get('timeout_seconds', 'n/a')} s",
    )

    left, right = st.columns([3, 2])
    with left:
        st.markdown("#### 🔻 Embudo de conversión")
        funnel = business.get("funnel", [])
        if funnel:
            st.bar_chart(
                pd.DataFrame(funnel).set_index("stage")["count"],
                height=260,
            )
            st.dataframe(
                pd.DataFrame(funnel).rename(
                    columns={"stage": "Etapa", "count": "Usuarios"}
                ),
                width="stretch",
                hide_index=True,
            )
    with right:
        st.markdown("#### 💰 Ingreso acumulado")
        daily = business.get("daily", [])
        if daily:
            st.line_chart(
                pd.DataFrame(daily).set_index("day")["cumulative_clp"],
                height=260,
            )
            st.caption(
                f"{business.get('period_days', 0)} días simulados · AOV "
                f"{business.get('aov_label', 'n/a')} · "
                f"{business.get('incremental_purchases', 0)} compras incrementales"
            )

    st.divider()
    st.markdown("#### 🎯 Siguiente mejor acción (prescriptivo determinista)")
    if prescriptions:
        cols = st.columns(min(3, len(prescriptions)))
        for col, item in zip(cols, prescriptions[:3]):
            with col:
                st.markdown(
                    f"""
                    <div class="card">
                      <div class="card-head">
                        <span class="badge badge-top">{item.get('action_label', item.get('action'))}</span>
                        <span class="badge badge-cat">{item.get('intent', 'n/a')}</span>
                      </div>
                      <div class="card-title">{item.get('product_name', item.get('product_id'))}</div>
                      <div class="card-meta">P(compra) {float(item.get('purchase_probability', 0))*100:.1f}% ·
                        lift esperado {item.get('expected_lift_pct', 0)}%</div>
                      <div class="card-desc">{item.get('message', '')}</div>
                      <div class="card-head">
                        <span class="price">+{format_clp(item.get('expected_incremental_clp', 0))}</span>
                        <span class="badge badge-cat">{item.get('discount_pct', 0)}% dcto</span>
                      </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        st.caption(
            f"Mezcla: {summary.get('by_action', {})} · impacto esperado "
            f"{format_clp(summary.get('expected_incremental_clp', 0))} · "
            f"intención alta {summary.get('high_intent', 0)}/{summary.get('total', 0)}"
        )
        with st.expander("Ver todas las prescripciones y la evidencia"):
            st.dataframe(
                pd.DataFrame(prescriptions)[
                    [
                        "product_id",
                        "action_label",
                        "intent",
                        "purchase_probability",
                        "discount_pct",
                        "expected_lift_pct",
                        "expected_incremental_clp",
                        "source",
                    ]
                ],
                width="stretch",
                hide_index=True,
            )
            st.json(prescriptions)
    else:
        st.info("No hay prescripciones: publica una interacción y actualiza el dashboard.")

    st.divider()
    st.markdown("#### 🧪 Evidencia de QA (10 pasos)")
    qa = cached_qa_report()
    if qa.get("available"):
        qa_summary = qa.get("summary", {})
        qa_cols = st.columns(4)
        qa_cols[0].metric("Pasos OK", f"{qa_summary.get('passed', 0)}/{qa_summary.get('total', 0)}")
        qa_cols[1].metric("Resultado", "APROBADO" if qa_summary.get("all_ok") else "CON FALLOS")
        qa_cols[2].metric("Duración", f"{qa.get('duration_seconds', 0)} s")
        qa_cols[3].metric("Fingerprint QA", qa.get("model_fingerprint", "n/a"))
        qa_steps = pd.DataFrame(qa.get("steps", []))
        if not qa_steps.empty:
            st.dataframe(
                qa_steps[["id", "name", "status", "duration_ms", "detail"]].rename(
                    columns={
                        "id": "#",
                        "name": "Paso",
                        "status": "Estado",
                        "duration_ms": "ms",
                        "detail": "Detalle",
                    }
                ),
                width="stretch",
                hide_index=True,
            )
        st.caption(
            f"Reporte: `{qa.get('path')}` · actualizado {qa.get('modified_at')} · "
            "regenerar con `python tests/qa_10_steps.py` o `make qa`."
        )
    else:
        st.info(
            "Aún no hay evidencia. Ejecuta `python tests/qa_10_steps.py` "
            "(o `make qa`) para generar `reports/qa_10_steps.json` y `.md`."
        )

    with st.expander("📋 Cobertura de los siete entregables"):
        st.dataframe(
            pd.DataFrame(
                [
                    {"Entregable": "1. Dashboard interactivo", "Implementación": "Esta pestaña + `POST/GET /v1/dashboard`"},
                    {"Entregable": "2. Testeo de 10 pasos", "Implementación": "`tests/qa_10_steps.py` + `reports/qa_10_steps.*`"},
                    {"Entregable": "3. Informe de mejora", "Implementación": "`docs/INFORME_MEJORA_PROCESO.md` + métricas aquí"},
                    {"Entregable": "4. Predictivo/prescriptivo", "Implementación": "P(compra) de la red + `recsys_core/prescriptive.py`"},
                    {"Entregable": "5. AIaaS", "Implementación": "`recsys_core/aiaas.py` con fallback local obligatorio"},
                    {"Entregable": "6. APIs REST", "Implementación": "`/v1/recommend`, `/v1/prescribe`, `/v1/events`, `/v1/bus/stats`"},
                    {"Entregable": "7. Bus de mensajes", "Implementación": "RabbitMQ durable + `docs/MIDDLEWARE_BUS.md`"},
                ]
            ),
            width="stretch",
            hide_index=True,
        )

    with st.expander("⚖️ Supuestos de la simulación de negocio"):
        for line in business.get("assumptions", []):
            st.markdown(f"- {line}")
        st.caption(
            "Las cifras son reproducibles: dependen del fingerprint del modelo y del "
            "vector de features, no de un número aleatorio por render."
        )

st.caption(
    "Demo didáctica · pesos reales en `model/model.pth` · "
    "código compartido en `recsys_core/` · `docker compose up --build` para levantar el stack completo."
)
