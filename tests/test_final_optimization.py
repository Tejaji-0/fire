import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from scripts.run_final_optimization import (
    CONFIG_PATH,
    assert_feature_policy,
    candidate_feature_names,
    choose_threshold,
    crossfit_calibration_scores,
    grouped_folds,
    load_config,
    prepare_features,
    reproduce_baseline,
    score_metrics,
    threshold_assessment,
    verify_saved_artifacts,
)


class FinalOptimizationTests(unittest.TestCase):
    def test_frozen_config_has_exact_candidate_order(self) -> None:
        config = load_config(CONFIG_PATH)
        self.assertEqual(
            [candidate["name"] for candidate in config["candidates"]],
            [
                "weather_context_logistic",
                "weather_context_hgb",
                "combined_pca_logistic",
                "combined_pca_hgb",
                "combined_pca_extra_trees",
                "summary_hgb",
            ],
        )
        self.assertFalse(config["optional_ensemble_included"])

    def test_threshold_requires_precision_and_recall_at_same_point(self) -> None:
        assessment = {
            "points": [
                {"threshold": .2, "precision": .50, "recall": .95},
                {"threshold": .8, "precision": .95, "recall": .50},
            ]
        }
        self.assertEqual(choose_threshold(assessment), .2)
        labels = np.array([1, 1, 0, 0])
        scores = np.array([.9, .1, .8, .2])
        measured = threshold_assessment(labels, scores)
        self.assertFalse(measured["joint90"])
        self.assertGreaterEqual(measured["best_recall_at_precision90"], 0)
        self.assertGreaterEqual(measured["best_precision_at_recall90"], 0)

    def test_threshold_fails_without_recall_90_point(self) -> None:
        assessment = {"points": [{"threshold": .5, "precision": 1.0, "recall": .5}]}
        with self.assertRaisesRegex(ValueError, "recall"):
            choose_threshold(assessment)

    def test_candidate_features_exclude_leakage_and_location(self) -> None:
        config = load_config()
        spectral = ["reflectance_10", "reflectance_11"]
        for candidate in config["candidates"]:
            features = candidate_feature_names(candidate, config, spectral)
            assert_feature_policy(features, config)
            self.assertFalse({"label", "split_group", "scene_id", "latitude", "longitude"} & set(features))
        for forbidden in ("label", "outcome_flag", "eligibility_status", "grid_x", "scene_id"):
            with self.assertRaises(ValueError):
                assert_feature_policy([forbidden], config)

    def test_grouped_folds_have_no_group_or_scene_overlap(self) -> None:
        rows = []
        for group in range(50):
            for label in (1, 0, 0):
                rows.append({"label": label, "split_group": f"group-{group}", "scene_id": f"scene-{group}"})
        frame = pd.DataFrame(rows)
        folds = grouped_folds(frame, load_config())
        self.assertEqual(len(folds), 5)
        for fit, check in folds:
            self.assertFalse(set(frame.iloc[fit].split_group) & set(frame.iloc[check].split_group))
            self.assertFalse(set(frame.iloc[fit].scene_id) & set(frame.iloc[check].scene_id))
            self.assertGreaterEqual(int(frame.iloc[check].label.sum()), 10)

    def test_crossfit_calibration_does_not_fit_check_labels(self) -> None:
        fold_ids = np.repeat(np.arange(5), 20)
        scores = np.linspace(.01, .99, 100)
        labels = np.tile([0, 1], 50)
        original = crossfit_calibration_scores(labels, scores, fold_ids)
        changed = labels.copy()
        changed[fold_ids == 0] = 1 - changed[fold_ids == 0]
        perturbed = crossfit_calibration_scores(changed, scores, fold_ids)
        for method in ("sigmoid", "isotonic"):
            np.testing.assert_allclose(original[method][fold_ids == 0], perturbed[method][fold_ids == 0], rtol=0, atol=0)

    def test_confusion_metrics_are_exact(self) -> None:
        labels = np.array([0, 0, 0, 1, 1, 1])
        scores = np.array([.1, .6, .2, .8, .3, .9])
        metrics = score_metrics(labels, scores, .5)
        self.assertEqual((metrics["tn"], metrics["fp"], metrics["fn"], metrics["tp"]), (2, 1, 1, 2))
        self.assertAlmostEqual(metrics["precision"], 2 / 3)
        self.assertAlmostEqual(metrics["recall"], 2 / 3)
        self.assertAlmostEqual(metrics["accuracy"], 4 / 6)
        self.assertAlmostEqual(metrics["f1"], 2 / 3)

    def test_spectral_summaries_keep_all_nan_rows_nan(self) -> None:
        frame = pd.DataFrame({
            "prediction_date": ["2023-01-01", "2023-01-02"],
            "acquisition_time": ["2022-12-31T00:00:00Z", "2023-01-01T00:00:00Z"],
            "reflectance_1": [np.nan, 1.0],
            "reflectance_2": [np.nan, 3.0],
        })
        prepared = prepare_features(frame, ["reflectance_1", "reflectance_2"])
        summary_columns = [column for column in prepared if column.startswith("spectral_")]
        self.assertTrue(prepared.loc[0, summary_columns].isna().all())
        self.assertEqual(prepared.loc[1, "spectral_mean"], 2.0)
        self.assertEqual(prepared.loc[1, "spectral_slope"], 1.0)

    def test_current_saved_baseline_reproduces_exactly(self) -> None:
        report, breakdown = reproduce_baseline()
        self.assertEqual(report["strongest_baselines"], {"average_precision": "weather_only", "recall": "combined"})
        self.assertEqual(report["models"]["combined"]["tp"], 9)
        self.assertEqual(report["models"]["weather_only"]["fp"], 318)
        self.assertFalse(breakdown.empty)

    def test_verify_only_rejects_tampered_artifact_before_loading(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            artifact = root / "model.joblib"
            artifact.write_bytes(b"trusted-local-fixture")
            digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
            (root / "selection_frozen_before_validation.json").write_text(
                json.dumps({"artifact_hashes": {"model.joblib": digest}}), encoding="utf-8"
            )
            artifact.write_bytes(b"tampered")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                verify_saved_artifacts(root)


if __name__ == "__main__":
    unittest.main()