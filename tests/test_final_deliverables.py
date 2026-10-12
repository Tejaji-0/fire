import hashlib
import json
import unittest
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score


ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / "artifacts/final_optimization_v2"
HOLDOUT = ROOT / "artifacts/independent_holdout_v1"


class FinalDeliverableTests(unittest.TestCase):
    def test_v1_is_explicitly_invalidated(self):
        text = (ROOT / "artifacts/final_optimization_v1/INVALIDATED.md").read_text(encoding="utf-8")
        self.assertIn("missing for every control", text)
        self.assertIn("not eligible evidence", text)

    def test_saved_predictions_reproduce_final_metrics(self):
        metrics = json.loads((ROOT / "FINAL_METRICS.json").read_text(encoding="utf-8"))
        frame = pd.read_csv(HOLDOUT / "predictions.csv")
        labels = frame.label.to_numpy(dtype=int)
        predicted = frame.predicted.astype(bool).to_numpy()
        tn, fp, fn, tp = confusion_matrix(labels, predicted, labels=[0, 1]).ravel()
        evaluation = metrics["independent_evaluation"]
        self.assertAlmostEqual(precision_score(labels, predicted), evaluation["precision"])
        self.assertAlmostEqual(recall_score(labels, predicted), evaluation["recall"])
        self.assertAlmostEqual(accuracy_score(labels, predicted), evaluation["accuracy"])
        self.assertAlmostEqual(f1_score(labels, predicted), evaluation["f1"])
        self.assertEqual((int(tn), int(fp), int(fn), int(tp)),
                 (evaluation["tn"], evaluation["fp"], evaluation["fn"], evaluation["tp"]))
        self.assertFalse(metrics["achieved_90_90"])
        self.assertFalse(metrics["acceptance_status"] == "ACCEPTED")

    def test_checkpoint_hash_and_test_policy(self):
        metrics = json.loads((ROOT / "FINAL_METRICS.json").read_text(encoding="utf-8"))
        checkpoint = ROOT / metrics["checkpoint"]["path"]
        self.assertEqual(hashlib.sha256(checkpoint.read_bytes()).hexdigest(), metrics["checkpoint"]["sha256"])
        self.assertEqual(metrics["acceptance_status"], "NOT_ACCEPTED")
        self.assertTrue(metrics["independent_evaluation"]["evaluation_once"])
        self.assertFalse(metrics["independent_evaluation"]["acceptance"]["accepted"])

    def test_scores_were_frozen_before_labels(self):
        protocol = json.loads((ROOT / "data/processed/independent_holdout_v1/protocol.json").read_text(encoding="utf-8"))
        score_manifest = json.loads((HOLDOUT / "score_manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(protocol["raw_firms_files_read"])
        self.assertFalse(protocol["sampling_frame_contains_outcomes"])
        self.assertEqual(score_manifest["status"], "scores_frozen_before_any_firms_read_or_label_access")
        self.assertEqual(score_manifest["threshold"], metrics_threshold())

    def test_final_report_does_not_claim_acceptance(self):
        report = (ROOT / "FINAL_RESULTS.md").read_text(encoding="utf-8")
        self.assertIn("90/90 achieved: NO", report)
        self.assertIn("Acceptance status: NOT ACCEPTED", report)
        self.assertIn("outcome-independent South Africa 2024 holdout", report)
        self.assertIn("No further tuning may use this South Africa holdout", report)


def metrics_threshold():
    return json.loads((ROOT / "FINAL_METRICS.json").read_text(encoding="utf-8"))["threshold"]


if __name__ == "__main__":
    unittest.main()
