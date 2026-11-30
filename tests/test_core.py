"""Pruebas rápidas del núcleo compartido (sin broker ni servidor)."""

from __future__ import annotations

import unittest

import numpy as np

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


if __name__ == "__main__":
    unittest.main()
