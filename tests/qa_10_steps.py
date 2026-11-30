"""Proceso de testeo de 10 pasos con evidencia reproducible.

Uso::

    python tests/qa_10_steps.py
    python tests/qa_10_steps.py --base-url http://127.0.0.1:8014
    python tests/qa_10_steps.py --skip-load          # sin ráfaga de latencia

Genera ``reports/qa_10_steps.json`` y ``reports/qa_10_steps.md`` con el
resultado de cada paso. Devuelve código 0 solo si los 10 pasos pasan.

Los pasos cubren los siete entregables: artefacto/modelo, contrato de features,
SLO, API v1, validación Pydantic, prescripción, bus RabbitMQ, verificación
híbrida, AIaaS con fallback y dashboard ejecutivo.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from typing import Any, Callable

import requests

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from recsys_core.data import CATALOGO, build_cold_start_candidates  # noqa: E402
from recsys_core.prescriptive import ACTION_CATALOG  # noqa: E402

FEATURE_KEYS = (
    "user_category_affinity",
    "past_views_product",
    "past_cart_adds",
    "product_popularity",
    "price_ratio_user_avg",
)

# Dos candidatos estables para las pruebas funcionales.
CANDIDATES = [
    {
        "product_id": "SKU-001",
        "user_category_affinity": 0.92,
        "past_views_product": 2,
        "past_cart_adds": 1,
        "product_popularity": 0.86,
        "price_ratio_user_avg": 1.06,
    },
    {
        "product_id": "SKU-006",
        "user_category_affinity": 0.74,
        "past_views_product": 1,
        "past_cart_adds": 0,
        "product_popularity": 0.55,
        "price_ratio_user_avg": 2.16,
    },
]
BASE_PAYLOAD = {
    "user_id": "USR-1042",
    "candidates": CANDIDATES,
    "threshold": 0.5,
}


def percentile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(int(q * (len(ordered) - 1)), len(ordered) - 1)]


def pick_base(explicit: str | None) -> str:
    candidates = [
        explicit or "",
        os.getenv("API_URL", ""),
        "http://127.0.0.1:8014",
        "http://localhost:8000",
    ]
    for base in filter(None, (value.rstrip("/") for value in candidates)):
        try:
            response = requests.get(f"{base}/health", timeout=2)
            if response.status_code == 200:
                return base
        except Exception:
            continue
    raise SystemExit(
        "No hay API disponible. Arranca la API (api.py) antes de ejecutar la QA."
    )


class Runner:
    """Ejecuta pasos, mide duración y acumula evidencia."""

    def __init__(self, base: str, session: requests.Session, skip_load: bool = False,
                 load_requests: int = 120, load_workers: int = 12) -> None:
        self.base = base
        self.session = session
        self.skip_load = skip_load
        self.load_requests = load_requests
        self.load_workers = load_workers
        self.steps: list[dict[str, Any]] = []
        self.fingerprint: str | None = None

    def run(self, step_id: int, name: str, fn: Callable[[], tuple[bool, str, dict[str, Any]]]) -> None:
        started = time.perf_counter()
        try:
            ok, detail, evidence = fn()
        except Exception as exc:  # noqa: BLE001 - la QA debe reportar, no abortar
            ok, detail, evidence = False, f"Excepción: {exc}", {"error": repr(exc)}
        duration = round((time.perf_counter() - started) * 1000, 2)
        self.steps.append(
            {
                "id": step_id,
                "name": name,
                "status": "PASS" if ok else "FAIL",
                "duration_ms": duration,
                "detail": detail,
                "evidence": evidence,
            }
        )
        print(f"[{'PASS' if ok else 'FAIL'}] {step_id:02d}. {name} ({duration:.0f} ms) - {detail}")

    # ------------------------------------------------------------------
    # Pasos
    # ------------------------------------------------------------------
    def step_artifact(self) -> tuple[bool, str, dict[str, Any]]:
        health = self.session.get(f"{self.base}/health", timeout=3).json()
        info = self.session.get(f"{self.base}/model/info", timeout=3).json()
        self.fingerprint = health.get("model_fingerprint")
        shapes = [layer["shape"] for layer in info["weights"]["layers"]]
        ok = (
            health.get("status") == "ok"
            and bool(health.get("model_loaded"))
            and bool(self.fingerprint)
            and health.get("artifact", {}).get("exists") is True
            and health.get("artifact", {}).get("size_bytes", 0) > 0
            and shapes == [[32, 5], [16, 32], [1, 16]]
        )
        detail = f"fingerprint {self.fingerprint} · {shapes}"
        return ok, detail, {
            "artifact": health.get("artifact"),
            "layers": shapes,
            "total_params": info["weights"]["total_params"],
            "available_optimizers": info.get("available_optimizers"),
        }

    def step_features(self) -> tuple[bool, str, dict[str, Any]]:
        candidates = build_cold_start_candidates()
        keys_ok = all(
            set(c) == {"product_id", *FEATURE_KEYS} for c in candidates
        )
        values_ok = all(
            0.0 <= c["user_category_affinity"] <= 1.0
            and 0.0 <= c["product_popularity"] <= 1.0
            and c["price_ratio_user_avg"] > 0
            and c["past_views_product"] >= 0
            and c["past_cart_adds"] >= 0
            for c in candidates
        )
        response = self.session.post(
            f"{self.base}/recommend",
            json={"user_id": "USR-9999", "candidates": candidates, "threshold": 0.5},
            timeout=3,
        )
        body = response.json()
        api_ok = response.status_code == 200 and body.get("count") == len(candidates)
        ok = keys_ok and values_ok and api_ok and len(candidates) == len(CATALOGO)
        detail = f"{len(candidates)} candidatos · 5 features · contrato {'OK' if api_ok else 'roto'}"
        return ok, detail, {
            "candidates": len(candidates),
            "feature_keys": list(FEATURE_KEYS),
            "min_affinity": min(c["user_category_affinity"] for c in candidates),
            "max_price_ratio": max(c["price_ratio_user_avg"] for c in candidates),
            "api_status": response.status_code,
        }

    def step_slo(self) -> tuple[bool, str, dict[str, Any]]:
        if self.skip_load:
            metrics = self.session.get(f"{self.base}/metrics", timeout=3).json()
            ok = metrics.get("p95_ms", 999) < 200 and metrics.get("errors", 1) == 0
            return ok, f"ráfaga omitida; p95 registrado {metrics.get('p95_ms')} ms", metrics

        for _ in range(10):
            self.session.post(f"{self.base}/v1/recommend", json=BASE_PAYLOAD, timeout=3)

        def one_call(_: int) -> tuple[float, int]:
            started = time.perf_counter()
            try:
                response = self.session.post(
                    f"{self.base}/v1/recommend", json=BASE_PAYLOAD, timeout=3
                )
                return (time.perf_counter() - started) * 1000, response.status_code
            except Exception:
                return 3000.0, 0

        started = time.perf_counter()
        with ThreadPoolExecutor(max_workers=self.load_workers) as pool:
            results = list(pool.map(one_call, range(self.load_requests)))
        wall = time.perf_counter() - started
        latencies = [ms for ms, _ in results]
        errors = sum(1 for _, status in results if status != 200)
        p50 = percentile(latencies, 0.50)
        p95 = percentile(latencies, 0.95)
        p99 = percentile(latencies, 0.99)
        server = self.session.get(f"{self.base}/metrics", timeout=3).json()
        ok = errors == 0 and p95 < 200
        detail = (
            f"{self.load_requests} req / {self.load_workers} hilos · "
            f"p95 {p95:.2f} ms · {errors} errores"
        )
        return ok, detail, {
            "requests": self.load_requests,
            "workers": self.load_workers,
            "errors": errors,
            "rps": round(self.load_requests / wall, 2),
            "p50_client_ms": round(p50, 2),
            "p95_client_ms": round(p95, 2),
            "p99_client_ms": round(p99, 2),
            "server_metrics": server,
            "slo_target_ms": 200,
        }

    def step_recommend(self) -> tuple[bool, str, dict[str, Any]]:
        response = self.session.post(
            f"{self.base}/v1/recommend", json=BASE_PAYLOAD, timeout=3
        )
        body = response.json()
        recs = body.get("recommendations", [])
        probs = [r["purchase_probability"] for r in recs]
        ok = (
            response.status_code == 200
            and body.get("count") == len(CANDIDATES)
            and probs == sorted(probs, reverse=True)
            and all(0.0 <= p <= 1.0 for p in probs)
            and bool(body.get("model_fingerprint"))
            and set(body.get("feature_importances", {})) == set(FEATURE_KEYS)
        )
        detail = f"{len(recs)} recomendaciones · top P={probs[0]:.3f}" if probs else "sin respuesta"
        return ok, detail, {
            "status_code": response.status_code,
            "recommendations": recs,
            "feature_importances": body.get("feature_importances"),
            "model_fingerprint": body.get("model_fingerprint"),
            "inference_ms": body.get("inference_ms"),
        }

    def step_validation(self) -> tuple[bool, str, dict[str, Any]]:
        empty = self.session.post(
            f"{self.base}/v1/recommend",
            json={"user_id": "X", "candidates": [], "threshold": 0.5},
            timeout=3,
        )
        out_of_range = self.session.post(
            f"{self.base}/v1/recommend",
            json={
                "user_id": "X",
                "candidates": [{**CANDIDATES[0], "user_category_affinity": 1.5}],
                "threshold": 0.5,
            },
            timeout=3,
        )
        bad_threshold = self.session.post(
            f"{self.base}/v1/recommend",
            json={**BASE_PAYLOAD, "threshold": 1.5},
            timeout=3,
        )
        statuses = [empty.status_code, out_of_range.status_code, bad_threshold.status_code]
        ok = statuses == [422, 422, 422]
        detail = f"payloads inválidos -> {statuses}"
        return ok, detail, {
            "empty_candidates": empty.status_code,
            "affinity_out_of_range": out_of_range.status_code,
            "threshold_out_of_range": bad_threshold.status_code,
            "expected": 422,
        }

    def step_prescribe(self) -> tuple[bool, str, dict[str, Any]]:
        response = self.session.post(
            f"{self.base}/v1/prescribe", json=BASE_PAYLOAD, timeout=5
        )
        body = response.json()
        prescriptions = body.get("prescriptions", [])
        actions_ok = all(p.get("action") in ACTION_CATALOG for p in prescriptions)
        message_ok = all(bool(p.get("message")) for p in prescriptions)
        summary = body.get("prescription_summary", {})
        ok = (
            response.status_code == 200
            and len(prescriptions) == len(CANDIDATES)
            and actions_ok
            and message_ok
            and summary.get("total") == len(prescriptions)
            and summary.get("expected_incremental_clp", 0) > 0
        )
        detail = f"{len(prescriptions)} prescripciones · " + ", ".join(
            f"{p['product_id']}={p['action']}" for p in prescriptions
        )
        return ok, detail, {
            "prescriptions": prescriptions,
            "summary": summary,
            "aiaas": body.get("aiaas"),
        }

    def step_bus(self) -> tuple[bool, str, dict[str, Any]]:
        before = self.session.get(f"{self.base}/v1/bus/stats", timeout=3).json()
        verify_before = self.session.get(f"{self.base}/verify/hybrid", timeout=3).json()
        processed_before = verify_before.get("worker", {}).get("events_processed", 0)
        event_id = f"qa-{uuid.uuid4().hex[:10]}"
        event = {
            "event_id": event_id,
            "timestamp": time.time(),
            "user_id": "USR-1042",
            "product_id": "SKU-001",
            "event_type": "view",
            "features": [CANDIDATES[0][key] for key in FEATURE_KEYS],
        }
        published = self.session.post(f"{self.base}/v1/events", json=event, timeout=3)
        publish_body = published.json() if published.content else {}
        processed_after = processed_before
        last_event_id = None
        verify_after = verify_before
        waited = 0.0
        for _ in range(30):
            verify_after = self.session.get(f"{self.base}/verify/hybrid", timeout=3).json()
            worker = verify_after.get("worker", {})
            processed_after = worker.get("events_processed", 0)
            last_event_id = worker.get("last_event_id")
            # El contador agregado sube, pero también validamos el evento exacto.
            if processed_after > processed_before or last_event_id == event_id:
                break
            time.sleep(0.2)
            waited += 0.2
        after = self.session.get(f"{self.base}/v1/bus/stats", timeout=3).json()
        event_seen = last_event_id == event_id
        ok = (
            before.get("available") is True
            and before.get("consumers", 0) >= 1
            and published.status_code == 200
            and publish_body.get("status") == "queued"
            and (processed_after > processed_before or event_seen)
        )
        detail = (
            f"consumidores {before.get('consumers')} · evento {event_id} en cola · "
            f"procesados {processed_before}->{processed_after} · "
            f"evento_confirmado={event_seen}"
        )
        return ok, detail, {
            "bus_before": before,
            "bus_after": after,
            "publish_status": published.status_code,
            "publish_body": publish_body,
            "event_id": event_id,
            "processed_before": processed_before,
            "processed_after": processed_after,
            "last_event_id": last_event_id,
            "event_confirmed": event_seen,
            "ack_wait_seconds": round(waited, 2),
        }

    def step_hybrid(self) -> tuple[bool, str, dict[str, Any]]:
        response = self.session.get(f"{self.base}/verify/hybrid", timeout=3)
        body = response.json()
        checks = body.get("checks", {})
        ok = response.status_code == 200 and bool(body.get("hybrid_ok")) and all(checks.values())
        detail = f"hybrid_ok={body.get('hybrid_ok')} · {sum(checks.values())}/{len(checks)} checks"
        return ok, detail, {
            "hybrid_ok": body.get("hybrid_ok"),
            "checks": checks,
            "latency": body.get("latency"),
            "worker": body.get("worker"),
            "queue": body.get("queue"),
        }

    def step_aiaas(self) -> tuple[bool, str, dict[str, Any]]:
        status = self.session.get(f"{self.base}/v1/aiaas/status", timeout=3).json()
        response = self.session.post(
            f"{self.base}/v1/prescribe",
            json={**BASE_PAYLOAD, "include_aiaas": True},
            timeout=5,
        )
        body = response.json()
        prescriptions = body.get("prescriptions", [])
        source = prescriptions[0].get("source") if prescriptions else None
        top_action = prescriptions[0].get("action") if prescriptions else None
        ok = (
            status.get("mode") in {"aiaas", "local-fallback", "degraded-fallback"}
            and response.status_code == 200
            and bool(prescriptions)
            and source in {"aiaas", "local-fallback", "local"}
            and bool(top_action)
        )
        detail = f"modo {status.get('mode')} · fuente {source}"
        return ok, detail, {
            "status": status,
            "response_source": source,
            "top_prescription": prescriptions[0] if prescriptions else None,
        }

    def step_dashboard(self) -> tuple[bool, str, dict[str, Any]]:
        response = self.session.post(
            f"{self.base}/v1/dashboard", json=BASE_PAYLOAD, timeout=5
        )
        body = response.json()
        business = body.get("business", {})
        funnel = business.get("funnel", [])
        daily = business.get("daily", [])
        quality = body.get("quality", {})
        first_call = (business.get("gmv_clp"), body.get("model_fingerprint"))
        second = self.session.post(
            f"{self.base}/v1/dashboard", json=BASE_PAYLOAD, timeout=5
        ).json()
        deterministic = first_call == (
            second.get("business", {}).get("gmv_clp"),
            second.get("model_fingerprint"),
        )
        default = self.session.get(f"{self.base}/v1/dashboard", timeout=5)
        default_body = default.json() if default.status_code == 200 else {}
        monotonic = all(
            funnel[i]["count"] >= funnel[i + 1]["count"] for i in range(len(funnel) - 1)
        ) if len(funnel) == 5 else False
        ok = (
            response.status_code == 200
            and business.get("gmv_clp", 0) > 0
            and business.get("incremental_revenue_clp", 0) > 0
            and len(funnel) == 5
            and monotonic
            and len(daily) == business.get("period_days")
            and "hybrid_ok" in quality
            and bool(body.get("prescriptions"))
            and bool(body.get("aiaas"))
            and deterministic
            and default.status_code == 200
        )
        detail = (
            f"GMV {business.get('gmv_label')} · uplift {business.get('relative_lift_pct')}% · "
            f"p-value {business.get('p_value_label', business.get('p_value'))} · determinista={deterministic}"
        )
        return ok, detail, {
            "business": business,
            "prescription_summary": body.get("prescription_summary"),
            "quality": quality,
            "bus": body.get("bus"),
            "aiaas": body.get("aiaas"),
            "deterministic": deterministic,
            "default_get_status": default.status_code,
            "default_user": default_body.get("user_id"),
        }

    # ------------------------------------------------------------------
    def execute(self) -> list[dict[str, Any]]:
        self.run(1, "Artefacto y topología del modelo", self.step_artifact)
        self.run(2, "Contrato de 5 features y cold-start", self.step_features)
        self.run(3, "SLO de latencia p95 < 200 ms", self.step_slo)
        self.run(4, "API v1 de recomendación", self.step_recommend)
        self.run(5, "Validación Pydantic de payloads", self.step_validation)
        self.run(6, "Capa prescriptiva v1", self.step_prescribe)
        self.run(7, "Bus RabbitMQ y ACK del worker", self.step_bus)
        self.run(8, "Verificación híbrida end-to-end", self.step_hybrid)
        self.run(9, "AIaaS con fallback local", self.step_aiaas)
        self.run(10, "Dashboard ejecutivo determinista", self.step_dashboard)
        return self.steps


def write_reports(payload: dict[str, Any], output_dir: Path) -> tuple[Path, Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "qa_10_steps.json"
    md_path = output_dir / "qa_10_steps.md"
    json_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = payload["summary"]
    lines = [
        "# QA de 10 pasos — RecSys híbrido",
        "",
        f"- **Generado:** {payload['generated_at']}",
        f"- **API:** `{payload['base_url']}`",
        f"- **Fingerprint:** `{payload['model_fingerprint']}`",
        f"- **Duración:** {payload['duration_seconds']} s",
        f"- **Resultado:** {summary['passed']}/{summary['total']} pasos OK "
        f"({'APROBADO' if summary['all_ok'] else 'CON FALLOS'})",
        "",
        "| # | Paso | Estado | Duración | Detalle |",
        "|---|---|---|---|---|",
    ]
    for step in payload["steps"]:
        icon = "PASS" if step["status"] == "PASS" else "FAIL"
        detail = str(step["detail"]).replace("|", "\\|")
        lines.append(
            f"| {step['id']} | {step['name']} | **{icon}** | {step['duration_ms']} ms | {detail} |"
        )
    lines.extend(["", "## Evidencia por paso", ""])
    for step in payload["steps"]:
        lines.extend(
            [
                f"### {step['id']}. {step['name']} — {step['status']}",
                "",
                f"{step['detail']}",
                "",
                "```json",
                json.dumps(step["evidence"], ensure_ascii=False, indent=2, default=str),
                "```",
                "",
            ]
        )
    md_path.write_text("\n".join(lines), encoding="utf-8")
    return json_path, md_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="QA de 10 pasos del RecSys híbrido")
    parser.add_argument("--base-url", default=None, help="URL de la API (default: API_URL o :8014)")
    parser.add_argument("--output-dir", default=str(ROOT / "reports"), help="Carpeta de reportes")
    parser.add_argument("--skip-load", action="store_true", help="Omite la ráfaga de latencia")
    parser.add_argument("--requests", type=int, default=120, help="Peticiones de la ráfaga")
    parser.add_argument("--workers", type=int, default=12, help="Hilos de la ráfaga")
    args = parser.parse_args(argv)

    base = pick_base(args.base_url)
    session = requests.Session()
    session.headers.update({"Content-Type": "application/json", "User-Agent": "recsys-qa/1.0"})
    runner = Runner(
        base,
        session,
        skip_load=args.skip_load,
        load_requests=max(10, args.requests),
        load_workers=max(1, args.workers),
    )
    started = time.perf_counter()
    print(f"API: {base}")
    steps = runner.execute()
    duration = round(time.perf_counter() - started, 2)
    passed = sum(1 for step in steps if step["status"] == "PASS")
    payload = {
        "schema_version": 1,
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base_url": base,
        "model_fingerprint": runner.fingerprint,
        "duration_seconds": duration,
        "summary": {
            "total": len(steps),
            "passed": passed,
            "failed": len(steps) - passed,
            "all_ok": passed == len(steps),
        },
        "steps": steps,
    }
    json_path, md_path = write_reports(payload, Path(args.output_dir))
    print(f"\nResultado: {passed}/{len(steps)} pasos OK en {duration} s")
    print(f"Reporte JSON: {json_path}")
    print(f"Reporte Markdown: {md_path}")
    return 0 if payload["summary"]["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
