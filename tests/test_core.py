"""Pruebas rápidas del núcleo compartido (sin broker ni servidor)."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from recsys_core.aiaas import prescribe as aiaas_prescribe
from recsys_core.aiaas import status as aiaas_status
from recsys_core.business import simulate_business
from recsys_core.config import FEATURE_NAMES, INPUT_DIM
from recsys_core.data import (
    CATALOGO,
    PERFILES,
    build_candidates,
    build_cold_start_candidates,
    cold_start_profile,
    empty_interactions,
    has_history,
    make_training_data,
    profile_by_id,
)
from recsys_core.model import (
    architecture,
    feature_importances,
    load_model,
    model_fingerprint,
    predict_batch,
    state_summary,
)
from recsys_core.prescriptive import next_best_action, prescribe_ranked, prescriptions_summary


class CoreTests(unittest.TestCase):
    def test_catalog_and_profiles_are_consistent(self) -> None:
        self.assertEqual(len(CATALOGO), 6)
        self.assertEqual(len({p["id"] for p in CATALOGO}), len(CATALOGO))
        for perfil in PERFILES.values():
            for product in CATALOGO:
                self.assertIn(product["categoria"], perfil["afinidades"])

    def test_candidates_have_same_feature_order_as_model(self) -> None:
        inter = {p["id"]: {"views": 1, "cart": 0} for p in CATALOGO}
        candidates = build_candidates(next(iter(PERFILES.values())), inter)
        self.assertEqual(len(candidates), len(CATALOGO))
        self.assertEqual(
            list(candidates[0].keys())[1:],
            list(FEATURE_NAMES),
        )

    def test_cold_start_helpers(self) -> None:
        self.assertEqual(cold_start_profile()["id"], "USR-9999")
        self.assertIsNone(profile_by_id("NO-USER"))
        self.assertIsNotNone(profile_by_id("USR-1042"))
        self.assertFalse(has_history(empty_interactions()))
        with_history = empty_interactions()
        with_history["SKU-001"]["views"] = 1
        self.assertTrue(has_history(with_history))

        candidates = build_cold_start_candidates()
        self.assertEqual(len(candidates), len(CATALOGO))
        for candidate in candidates:
            self.assertEqual(candidate["past_views_product"], 0)
            self.assertEqual(candidate["past_cart_adds"], 0)
            self.assertAlmostEqual(candidate["user_category_affinity"], 0.35)

    def test_worker_stats_writes_are_thread_safe(self) -> None:
        import recsys_core.telemetry as telemetry

        errors: list[Exception] = []
        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "worker_stats.json"

            def writer(index: int) -> None:
                try:
                    telemetry.write_worker_stats({"events_processed": index})
                except Exception as exc:  # pragma: no cover - diagnóstico
                    errors.append(exc)

            with patch.object(telemetry, "WORKER_STATS_PATH", target):
                threads = [threading.Thread(target=writer, args=(i,)) for i in range(20)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()

            self.assertFalse(errors, f"escrituras concurrentes fallaron: {errors[:3]}")
            payload = json.loads(target.read_text(encoding="utf-8"))
            self.assertIn("events_processed", payload)
            self.assertIn("updated_at", payload)

    def test_worker_stats_aggregate_across_processes(self) -> None:
        import recsys_core.telemetry as telemetry

        with tempfile.TemporaryDirectory() as td:
            target = Path(td) / "worker_stats.json"
            with patch.object(telemetry, "WORKER_STATS_PATH", target):
                telemetry.write_worker_stats(
                    {"worker_id": "worker-a", "events_processed": 3}
                )
                telemetry.write_worker_stats(
                    {"worker_id": "worker-b", "events_processed": 2}
                )
                stats = telemetry.read_worker_stats()
                # El contador de un worker no puede retroceder.
                telemetry.write_worker_stats(
                    {"worker_id": "worker-a", "events_processed": 1}
                )
                after_rewind = telemetry.read_worker_stats()
            payload = json.loads(target.read_text(encoding="utf-8"))

        self.assertEqual(stats["events_processed"], 5)
        self.assertEqual(stats["worker_count"], 2)
        self.assertEqual(after_rewind["events_processed"], 5)
        self.assertIn("workers", payload)
        self.assertEqual(set(payload["workers"]), {"worker-a", "worker-b"})

    def test_model_loads_and_predicts_in_batch(self) -> None:
        model = load_model()
        self.assertEqual(model.net[0].in_features, INPUT_DIM)
        probs = predict_batch(model, [[0.9, 2.0, 1.0, 0.8, 1.05], [0.2, 0, 0, 0.4, 2.0]])
        self.assertEqual(probs.shape, (2,))
        self.assertTrue(np.all((probs >= 0) & (probs <= 1)))
        self.assertEqual(len(predict_batch(model, [])), 0)

    def test_importances_are_normalized(self) -> None:
        model = load_model()
        importances = feature_importances(model)
        self.assertEqual(len(importances), INPUT_DIM)
        self.assertAlmostEqual(sum(importances), 1.0, places=3)

    def test_artifact_introspection(self) -> None:
        model = load_model()
        summary = state_summary(model)
        self.assertEqual(len(summary["layers"]), 3)
        self.assertEqual(summary["total_params"], 5 * 32 + 32 + 32 * 16 + 16 + 16 + 1)
        self.assertEqual(len(model_fingerprint(model)), 12)
        self.assertEqual(len(architecture()["layers"]), 7)

    def test_training_data_is_deterministic_and_vectorized(self) -> None:
        x1, y1, _ = make_training_data(n=200, seed=7)
        x2, y2, _ = make_training_data(n=200, seed=7)
        self.assertEqual(x1.shape, (200, INPUT_DIM))
        self.assertEqual(y1.shape, (200,))
        np.testing.assert_array_equal(x1, x2)
        np.testing.assert_array_equal(y1, y2)
        self.assertTrue(set(np.unique(y1)).issubset({0.0, 1.0}))

    def test_prescriptive_policy_is_deterministic(self) -> None:
        product = next(p for p in CATALOGO if p["id"] == "SKU-001")
        cases = [
            (0.90, {"views": 0, "cart": 0, "affinity": 0.9}, "BUNDLE"),
            (0.70, {"views": 1, "cart": 1, "affinity": 0.8}, "CIERRE_ASISTIDO"),
            (0.50, {"views": 0, "cart": 0, "affinity": 0.5}, "DESCUENTO"),
            (0.35, {"views": 0, "cart": 0, "affinity": 0.4}, "RECOMPRA"),
            (0.05, {"views": 0, "cart": 0, "affinity": 0.1}, "NUTRIR"),
        ]
        for probability, context, expected in cases:
            first = next_best_action(product, probability, context)
            second = next_best_action(product, probability, context)
            self.assertEqual(first, second)
            self.assertEqual(first["action"], expected)
            self.assertIn(first["intent"], {"alta", "media", "baja", "fría"})
            self.assertTrue(first["message"])

        bundle = next_best_action(product, 0.9, {"views": 0, "cart": 0})
        self.assertEqual(bundle["bundle_with"], "SKU-006")

        ranked = [{"product_id": p["id"], "purchase_probability": 0.5} for p in CATALOGO]
        prescriptions = prescribe_ranked(ranked, CATALOGO, limit=3)
        summary = prescriptions_summary(prescriptions)
        self.assertEqual(len(prescriptions), 3)
        self.assertEqual(summary["total"], 3)
        self.assertGreater(summary["expected_incremental_clp"], 0)

    def test_business_simulation_is_deterministic_and_coherent(self) -> None:
        ranked = [
            {"product_id": "SKU-001", "purchase_probability": 0.82},
            {"product_id": "SKU-003", "purchase_probability": 0.64},
            {"product_id": "SKU-006", "purchase_probability": 0.41},
        ]
        prescriptions = prescribe_ranked(ranked, CATALOGO)
        first = simulate_business(ranked, prescriptions, fingerprint="f7d504e4f588")
        second = simulate_business(ranked, prescriptions, fingerprint="f7d504e4f588")
        self.assertEqual(first["gmv_clp"], second["gmv_clp"])
        self.assertEqual(first["daily"], second["daily"])
        self.assertGreater(first["gmv_clp"], first["baseline_gmv_clp"])
        self.assertGreater(first["incremental_revenue_clp"], 0)
        self.assertGreaterEqual(first["p_value"], 0.0)
        self.assertLessEqual(first["p_value"], 1.0)
        funnel = first["funnel"]
        self.assertEqual(len(funnel), 5)
        for before, after in zip(funnel, funnel[1:]):
            self.assertGreaterEqual(before["count"], after["count"])
        self.assertEqual(len(first["daily"]), first["period_days"])
        self.assertTrue(first["assumptions"])
        self.assertEqual(first["coverage_pct"], 50.0)

    def test_aiaas_falls_back_to_local_when_disabled(self) -> None:
        local = next_best_action(CATALOGO[0], 0.7, {"views": 0, "cart": 0})
        with patch.dict(
            os.environ,
            {"AIAAS_ENABLED": "0", "AIAAS_BASE_URL": ""},
            clear=False,
        ):
            result = aiaas_prescribe("USR-1042", CATALOGO[0]["id"], 0.7, {}, local)
            status = aiaas_status()
        self.assertEqual(result["source"], "local-fallback")
        self.assertEqual(result["provider"], "local")
        self.assertEqual(result["action"], local["action"])
        self.assertEqual(status["mode"], "local-fallback")
        self.assertIn("calls", status["stats"])
        self.assertGreaterEqual(status["stats"]["calls"], 1)


if __name__ == "__main__":
    unittest.main()
