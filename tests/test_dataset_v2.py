import builtins
import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

import scripts.build_dataset_v2 as build
import scripts.train_dataset_v2 as train


def incident(identifier, discovered, cell_x=10, cell_y=20, object_id=1):
    return {
        "OBJECTID": object_id, "UniqueFireIdentifier": identifier,
        "discovery_utc": discovered, "cell_x": cell_x, "cell_y": cell_y,
    }


def arcgis_feature(object_id, identifier="fire-1", discovered=1530403200000):
    attributes = {field: None for field in build.REQUIRED_INCIDENT_FIELDS}
    attributes.update({
        "OBJECTID": object_id, "UniqueFireIdentifier": identifier,
        "FireDiscoveryDateTime": discovered, "IncidentTypeCategory": "WF",
        "InitialLatitude": 40.0, "InitialLongitude": -120.0,
    })
    return {"attributes": attributes, "geometry": {"x": -120.0, "y": 40.0}}


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, payloads):
        self.payloads = iter(payloads)
        self.parameters = []

    def get(self, _url, params, timeout):
        self.parameters.append(params)
        return FakeResponse(next(self.payloads))


class DatasetV2SamplingTests(unittest.TestCase):
    def setUp(self):
        self.cells = pd.DataFrame({
            "cell_id": ["a", "b", "c"], "grid_x": [0, 5000, 10000], "grid_y": [0, 0, 0],
            "longitude": [-120.0, -119.9, -119.8], "latitude": [40.0, 40.0, 40.0],
            "state": ["CA", "CA", "CA"],
        })

    def test_sampling_is_deterministic_and_has_no_label_input_or_output(self):
        first = build.freeze_uniform_opportunities(self.cells, 2020, 20, seed=42)
        second = build.freeze_uniform_opportunities(self.cells, 2020, 20, seed=42)
        pd.testing.assert_frame_equal(first, second)
        self.assertNotIn("label", first.columns)
        self.assertEqual(first.sample_id.nunique(), len(first))

    def test_inclusion_probability_is_exact_uniform_formula(self):
        self.assertEqual(build.inclusion_probability(100000, 1000, 184), 100000 / (1000 * 184))
        with self.assertRaises(ValueError):
            build.inclusion_probability(200000, 1000, 184)


class DatasetV2IsolationTests(unittest.TestCase):
    def test_legacy_independent_holdout_paths_are_rejected(self):
        with self.assertRaises(ValueError):
            build.assert_isolated_path(Path("data/processed/independent_holdout_v1/features.csv"))
        with self.assertRaises(ValueError):
            build.assert_isolated_path(Path("artifacts/independent_holdout_v1/evaluation.json"))

    def test_development_incident_loader_never_opens_sealed_acceptance(self):
        config = copy.deepcopy(build.load_config())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config["paths"]["raw_root"] = "raw"
            config["paths"]["acceptance_sealed"] = "raw/acceptance_sealed/2024.jsonl"
            development = root / "raw" / "development"
            development.mkdir(parents=True)
            for year in range(2018, 2024):
                (development / f"{year}.jsonl").write_text("", encoding="utf-8")
            sealed = root / "raw" / "acceptance_sealed" / "2024.jsonl"
            sealed.parent.mkdir(parents=True)
            sealed.write_text("TOP SECRET", encoding="utf-8")
            original_open = Path.open
            opened = []

            def guarded_open(path, *args, **kwargs):
                opened.append(path.resolve())
                if path.resolve() == sealed.resolve():
                    raise AssertionError("sealed acceptance file opened")
                return original_open(path, *args, **kwargs)

            with patch.object(build, "REPO_ROOT", root), patch.object(Path, "open", guarded_open):
                self.assertEqual(build.load_development_incidents(config), [])
            self.assertNotIn(sealed.resolve(), opened)

    def test_development_training_rejects_acceptance_rows(self):
        config = copy.deepcopy(build.load_config())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            processed = root / config["paths"]["processed_root"]
            processed.mkdir(parents=True)
            cohort = processed / "development_cohort.csv"
            pd.DataFrame({
                "year": [2024], "split": ["acceptance"], "sample_id": ["x"], "eligible": [True],
            }).to_csv(cohort, index=False)
            manifest = {
                "status": "complete", "acceptance_evaluated": False,
                "config_sha256": build.sha256_file(config_path), "cohort_sha256": build.sha256_file(cohort),
                "years": config["splits"]["train"] + config["splits"]["development"],
            }
            (processed / "development_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with patch.object(train, "REPO_ROOT", root), patch.object(train, "CONFIG_PATH", config_path):
                with self.assertRaisesRegex(ValueError, "Acceptance rows"):
                    train.verify_development_inputs(config)


class DatasetV2ArcGISTests(unittest.TestCase):
    def setUp(self):
        self.config = copy.deepcopy(build.load_config())
        self.config["sources"]["wfigs"]["page_size"] = 2
        self.config["sources"]["wfigs"]["verified_wf_counts"] = {}

    def test_count_prequery_pagination_order_and_exact_dedup(self):
        session = FakeSession([
            {"count": 3},
            {"features": [arcgis_feature(1), arcgis_feature(2, "fire-2")], "exceededTransferLimit": True},
            {"features": [arcgis_feature(3, "fire-3")], "exceededTransferLimit": False},
        ])
        records = list(build.iter_arcgis_incidents(session, self.config, 2018))
        self.assertEqual([row["attributes"]["OBJECTID"] for row in records], [1, 2, 3])
        self.assertEqual(session.parameters[1]["resultOffset"], 0)
        self.assertEqual(session.parameters[2]["resultOffset"], 2)
        self.assertEqual(session.parameters[1]["orderByFields"], "OBJECTID")
        self.assertEqual(session.parameters[1]["outSR"], 4326)

    def test_duplicate_objectid_and_transfer_anomalies_fail_closed(self):
        duplicate = FakeSession([
            {"count": 2},
            {"features": [arcgis_feature(1), arcgis_feature(1)], "exceededTransferLimit": False},
        ])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(build.iter_arcgis_incidents(duplicate, self.config, 2018))
        anomalous = FakeSession([
            {"count": 1},
            {"features": [arcgis_feature(1)], "exceededTransferLimit": True},
        ])
        with self.assertRaisesRegex(ValueError, "remained true"):
            list(build.iter_arcgis_incidents(anomalous, self.config, 2018))

    def test_incident_dedup_keeps_earliest_and_drops_missing_ids(self):
        rows = [
            incident("same", "2020-07-02T00:00:00+00:00", object_id=2),
            incident("same", "2020-07-01T00:00:00+00:00", object_id=1),
            incident("", "2020-06-01T00:00:00+00:00", object_id=3),
        ]
        result = build.deduplicate_incidents(rows)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["OBJECTID"], 1)


class DatasetV2SciencePolicyTests(unittest.TestCase):
    def test_target_and_history_windows_are_half_open(self):
        rows = [
            incident("history-start", "2020-06-01T00:00:00+00:00", 9, 19, 1),
            incident("issue-positive", "2020-07-01T00:00:00+00:00", 10, 20, 2),
            incident("end-excluded", "2020-07-08T00:00:00+00:00", 10, 20, 3),
        ]
        result = build.label_opportunity(10, 20, date(2020, 7, 1), rows)
        self.assertFalse(result["quiet_history"])
        self.assertEqual(result["label"], 1)
        self.assertEqual(result["outcome_incident_ids"], "issue-positive")

    def test_incident_at_issue_is_not_past_history(self):
        result = build.label_opportunity(10, 20, date(2020, 7, 1), [
            incident("issue", "2020-07-01T00:00:00+00:00", 10, 20),
        ])
        self.assertTrue(result["quiet_history"])
        self.assertEqual(result["label"], 1)

    def test_predictor_cutoff_blocks_issue_minus_one_and_future(self):
        issue = date(2023, 8, 10)
        self.assertEqual(build.predictor_end_date(issue), date(2023, 8, 8))
        build.assert_predictor_dates(issue, [date(2023, 8, 1), date(2023, 8, 8)])
        with self.assertRaises(ValueError):
            build.assert_predictor_dates(issue, [date(2023, 8, 9)])

    def test_observation_eligibility_requires_count_and_both_masks(self):
        self.assertTrue(build.observation_eligible(1, True, True))
        self.assertFalse(build.observation_eligible(0, True, True))
        self.assertFalse(build.observation_eligible(1, False, True))
        with self.assertRaises(ValueError):
            build.observation_eligible(None, True, True)

    def test_issue_day_viirs_and_observation_are_never_predictors(self):
        frame = pd.DataFrame({
            "label": [0, 1], "era5_temperature_2m_mean_7d": [280.0, 290.0],
            "viirs_m5_audit": [1.0, 2.0], "viirs_ndvi_audit": [.2, .4],
            "observation_opportunity": [1, 1], "modis_landcover_lag2": [1, 2],
        })
        numeric, categorical = train.predictor_columns(frame, build.load_config())
        self.assertEqual(numeric, ["era5_temperature_2m_mean_7d"])
        self.assertEqual(categorical, ["modis_landcover_lag2"])


class DatasetV2TrainingPolicyTests(unittest.TestCase):
    def test_temporal_oof_never_checks_development_or_acceptance(self):
        rows = []
        for year in range(2018, 2025):
            rows.extend([{"year": year, "label": 0}, {"year": year, "label": 1}])
        frame = pd.DataFrame(rows)
        folds = train.temporal_folds(frame, build.load_config())
        checked_years = {int(frame.iloc[index].year) for _, check in folds for index in check}
        self.assertEqual(checked_years, {2021, 2022})
        for fit, check in folds:
            self.assertLess(frame.iloc[fit].year.max(), frame.iloc[check].year.min())

    def test_frozen_threshold_is_applied_unchanged_to_gate_metrics(self):
        labels = np.array([0, 0, 1, 1])
        scores = np.array([.1, .6, .7, .9])
        report = train.metrics(labels, scores, .65)
        self.assertEqual(report["threshold"], .65)
        self.assertEqual((report["tn"], report["fp"], report["fn"], report["tp"]), (2, 0, 0, 2))

    def test_threshold_prefers_recall_subject_to_precision_target(self):
        labels = np.array([0, 0, 1, 1])
        scores = np.array([.1, .2, .8, .9])
        threshold, report = train.choose_threshold(labels, scores)
        self.assertEqual(report["rule"], "maximize_recall_at_precision_ge_0.90")
        self.assertEqual(report["recall"], 1.0)
        self.assertEqual(threshold, .8)

    def test_incomplete_extraction_blocks_training(self):
        config = copy.deepcopy(build.load_config())
        with tempfile.TemporaryDirectory() as directory, patch.object(train, "REPO_ROOT", Path(directory)):
            with self.assertRaisesRegex(RuntimeError, "incomplete"):
                train.verify_development_inputs(config)

    def test_tampered_cohort_hash_blocks_training(self):
        config = copy.deepcopy(build.load_config())
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            config_path = root / "config.json"
            config_path.write_text(json.dumps(config), encoding="utf-8")
            processed = root / config["paths"]["processed_root"]
            processed.mkdir(parents=True)
            cohort = processed / "development_cohort.csv"
            cohort.write_text("sample_id,year,split,eligible\nx,2023,development,True\n", encoding="utf-8")
            manifest = {
                "status": "complete", "acceptance_evaluated": False,
                "config_sha256": build.sha256_file(config_path), "cohort_sha256": "bad",
                "years": config["splits"]["train"] + config["splits"]["development"],
            }
            (processed / "development_manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            with patch.object(train, "REPO_ROOT", root), patch.object(train, "CONFIG_PATH", config_path):
                with self.assertRaisesRegex(ValueError, "hash mismatch"):
                    train.verify_development_inputs(config)

    def test_checkpoint_hash_tamper_is_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "batch.csv"; data.write_text("sample_id\na\n", encoding="utf-8")
            checkpoint = root / "batch.json"
            signature = {"config_sha256": "a", "source_manifest_sha256": "b", "sampling_manifest_sha256": "c"}
            checkpoint.write_text(json.dumps({"signature": signature, "data_file": "batch.csv", "data_sha256": build.sha256_file(data)}), encoding="utf-8")
            build.verify_checkpoint(checkpoint, signature)
            data.write_text("sample_id\nb\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build.verify_checkpoint(checkpoint, signature)


if __name__ == "__main__":
    unittest.main()