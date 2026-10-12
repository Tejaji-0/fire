import ast
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd

import scripts.run_independent_holdout as holdout


def sampling_row(**changes):
    row = {
        "sample_id": "holdout-v1:scene-a:10:20",
        "scene_id": "scene-a",
        "region": "South Africa",
        "grid_x": 10,
        "grid_y": 20,
        "longitude": 25.0,
        "latitude": -25.0,
        "acquisition_time": "2024-01-01T12:00:00+00:00",
        "prediction_date": "2024-01-02",
        "sampling_probability": 0.5,
    }
    row.update(changes)
    return row


def protocol_config():
    return {
        "sampling": {"cells_per_scene": 2, "seed": 42, "sample_id_prefix": "holdout-v1", "grid_meters": 5000},
        "region": {"country": "South Africa", "bounds_wgs84": [24, -30, 30, -24]},
        "acceptance": {"minimum_precision": 0.9, "minimum_recall": 0.9, "minimum_positives": 100,
                       "minimum_negatives": 100, "minimum_acquisition_date_groups": 30, "require_both_classes": True},
        "frozen_model": {"threshold": 0.154192987},
        "bootstrap": {"replicates": 20, "seed": 42},
    }


class SamplingProtocolTests(unittest.TestCase):
    def test_scene_sampling_is_deterministic_and_has_no_outcomes(self):
        scene = {"scene_id": "S1", "acquisition_time": "2024-04-03T10:00:00+00:00"}
        candidates = [{"grid_x": value, "grid_y": 1, "longitude": 25 + value / 100, "latitude": -25.0} for value in range(8)]
        first = holdout.sample_scene_records(scene, candidates, protocol_config())
        second = holdout.sample_scene_records(scene, candidates, protocol_config())
        self.assertEqual(first, second)
        self.assertEqual(len(first), 2)
        self.assertEqual(len({row["grid_x"] for row in first}), 2)
        self.assertTrue(all(row["sampling_probability"] == 0.25 for row in first))
        holdout.validate_sampling_schema(pd.DataFrame(first, columns=holdout.SAMPLING_COLUMNS))
        self.assertFalse(any(token in column for column in first[0] for token in ("label", "outcome", "quiet")))

    def test_sampling_schema_rejects_outcome_columns(self):
        frame = pd.DataFrame([sampling_row()])
        frame["label"] = 0
        with self.assertRaises(ValueError):
            holdout.validate_sampling_schema(frame)

    def test_canonical_scene_and_cell_date_overlap_are_excluded(self):
        records = [sampling_row(scene_id="used", sample_id="used"), sampling_row(scene_id="new", sample_id="pair"),
                   sampling_row(scene_id="new", grid_x=11, sample_id="kept")]
        cohort = pd.DataFrame({"granule_id": ["used", None], "grid_x": [99, 10], "grid_y": [99, 20],
                               "prediction_date": ["2023-01-01", "2024-01-02"]})
        kept, audit = holdout.exclude_canonical_overlap(records, cohort)
        self.assertEqual([row["sample_id"] for row in kept], ["kept"])
        self.assertEqual(audit, {"scene_record_exclusions": 1, "cell_date_exclusions": 1})

    def test_physical_dedup_uses_latest_acquisition_then_scene_id(self):
        records = [
            sampling_row(sample_id="old", scene_id="z", acquisition_time="2024-01-01T10:00:00+00:00"),
            sampling_row(sample_id="later-z", scene_id="z", acquisition_time="2024-01-01T11:00:00+00:00"),
            sampling_row(sample_id="later-a", scene_id="a", acquisition_time="2024-01-01T11:00:00+00:00"),
        ]
        kept, count = holdout.deduplicate_physical_records(records)
        self.assertEqual(count, 2)
        self.assertEqual(kept[0]["sample_id"], "later-a")


class LabelAndEvaluationTests(unittest.TestCase):
    def test_quiet_and_outcome_windows_are_half_open(self):
        issue = pd.Timestamp("2024-06-10")
        base = {(0, 0, issue - pd.Timedelta(days=31)), (0, 0, issue + pd.Timedelta(days=7))}
        self.assertEqual(holdout.label_from_events(0, 0, issue, base), (True, 0))
        self.assertEqual(holdout.label_from_events(0, 0, issue, base | {(1, 1, issue - pd.Timedelta(days=30))}), (False, 0))
        self.assertEqual(holdout.label_from_events(0, 0, issue, base | {(0, 0, issue)}), (True, 1))
        self.assertEqual(holdout.label_from_events(0, 0, issue, base | {(0, 0, issue + pd.Timedelta(days=6))}), (True, 1))

    def test_acceptance_uses_frozen_point_and_support_gate(self):
        config = protocol_config()
        rows = []
        for index in range(200):
            rows.append({"label": int(index < 100), "acquisition_time": f"2024-{index % 12 + 1:02d}-{index % 28 + 1:02d}T00:00:00Z"})
        frame = pd.DataFrame(rows)
        metrics = {"precision": 0.95, "recall": 0.95}
        accepted = holdout.acceptance_decision(metrics, frame, config)
        self.assertTrue(accepted["accepted"])
        too_small = holdout.acceptance_decision(metrics, frame.iloc[:99], config)
        self.assertFalse(too_small["accepted"])
        self.assertFalse(too_small["checks"]["minimum_positive_support"])

    def test_group_bootstrap_is_deterministic_and_reports_invalid_denominators(self):
        frame = pd.DataFrame({
            "label": [0, 0, 1, 1], "score": [0.1, 0.2, 0.8, 0.9],
            "acquisition_time": ["2024-01-01T01:00:00Z", "2024-01-01T02:00:00Z", "2024-01-02T01:00:00Z", "2024-01-02T02:00:00Z"],
        })
        first = holdout.group_bootstrap(frame, 0.5, 30, 42)
        second = holdout.group_bootstrap(frame, 0.5, 30, 42)
        self.assertEqual(first, second)
        self.assertGreater(first["precision"]["invalid_denominator_replicates"], 0)
        self.assertGreater(first["recall"]["invalid_denominator_replicates"], 0)

    def test_started_without_complete_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            holdout.atomic_json(root / "evaluation_started.json", {"status": "started_once"})
            with self.assertRaises(RuntimeError):
                holdout.evaluate_once(pd.DataFrame(), protocol_config(), root, root / "figures")


class OrderingAndIntegrityTests(unittest.TestCase):
    def test_labels_without_score_manifest_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pd.DataFrame([{"label": 0}]).to_csv(root / "label_audit.csv", index=False)
            with self.assertRaises(RuntimeError):
                holdout.assert_score_precedes_labels(root)

    def test_run_calls_label_loader_only_after_score_manifest_is_frozen(self):
        with tempfile.TemporaryDirectory(dir=holdout.REPO_ROOT) as directory:
            temporary = Path(directory)
            relative = temporary.relative_to(holdout.REPO_ROOT)
            processed = temporary / "processed"
            artifacts = temporary / "artifacts"
            processed.mkdir()
            (processed / "protocol.json").write_text("{}", encoding="utf-8")
            config = protocol_config() | {"outputs": {"prepared": (relative / "processed").as_posix(),
                                                       "artifacts": (relative / "artifacts").as_posix(),
                                                       "figures": (relative / "figures").as_posix()}}
            config_path = temporary / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            frame = pd.DataFrame([sampling_row()])
            scores = frame.assign(score=0.8, predicted=True)

            def freeze(*_args):
                artifacts.mkdir(parents=True, exist_ok=True)
                holdout.atomic_json(artifacts / "score_manifest.json", {"status": "frozen"})
                return scores

            def load_events(_config):
                self.assertTrue((artifacts / "score_manifest.json").exists())
                return set(), {"synthetic": True}

            labels = scores.assign(quiet=True, label=0)
            with patch.object(holdout, "validate_frozen_protocol", return_value=(frame, {})), \
                    patch.object(holdout, "extract_features", return_value=frame), \
                    patch.object(holdout, "quality_eligible", return_value=(frame, frame)), \
                    patch.object(holdout, "freeze_scores", side_effect=freeze), \
                    patch.object(holdout, "join_labels", return_value=(labels, labels)), \
                    patch.object(holdout, "evaluate_once", return_value={"synthetic": True}):
                result = holdout.run(config_path, event_loader=load_events)
            self.assertTrue(result["completed"])

    def test_verify_protocol_detects_sampling_tamper_without_external_access(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text("{}", encoding="utf-8")
            frame_path = root / "sampling_frame_before_features_and_labels.csv"
            pd.DataFrame([sampling_row()], columns=holdout.SAMPLING_COLUMNS).to_csv(frame_path, index=False)
            protocol = {"scientific_config_sha256": holdout.sha256_file(config_path),
                        "sampling_frame_sha256": holdout.sha256_file(frame_path),
                        "source_config_model_selection_cohort_hashes": {}}
            holdout.atomic_json(root / "protocol.json", protocol)
            with patch.object(holdout, "frozen_source_hashes", return_value={}):
                holdout.validate_frozen_protocol(config_path, {}, root)
                frame_path.write_text(frame_path.read_text(encoding="utf-8") + "tamper\n", encoding="utf-8")
                with self.assertRaises(ValueError):
                    holdout.validate_frozen_protocol(config_path, {}, root)

    def test_runner_never_refits_and_threshold_constant_is_immutable(self):
        source = Path(holdout.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        fit_calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "fit"]
        self.assertEqual(fit_calls, [])
        config = holdout.load_config()
        self.assertEqual(config["frozen_model"]["threshold"], 0.15419298718664945)


if __name__ == "__main__":
    unittest.main()