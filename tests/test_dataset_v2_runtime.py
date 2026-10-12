import unittest
from unittest.mock import patch

from scripts import resume_dataset_v2_bounded as resume


class BoundedResumeTests(unittest.TestCase):
    def test_refuses_duplicate_active_extractor_before_loading_config(self):
        with (patch.object(resume, "other_extractors", return_value=[{"pid": 10, "command": "extract"}]),
              patch.object(resume.build, "load_config") as load):
            with self.assertRaisesRegex(RuntimeError, "Refusing duplicate"):
                resume.main([])
            load.assert_not_called()

    def test_bounded_settings_and_resume_are_applied_without_science_changes(self):
        calls = []
        config = {"frozen": True}
        with (patch.object(resume, "other_extractors", return_value=[]),
              patch.object(resume.build, "load_config", return_value=config),
              patch.object(resume.build, "extract_features", side_effect=lambda value, years, resume: calls.append((value, years, resume))),
              patch.object(resume.ee, "Initialize")):
            resume.main(["--deadline-ms", "120000", "--retries", "2", "--years", "2018", "2019"])
        self.assertEqual(calls, [(config, [2018, 2019], True)])

    def test_unreviewed_transport_settings_fail_closed(self):
        with patch.object(resume, "other_extractors", return_value=[]):
            for arguments in (["--deadline-ms", "0"], ["--retries", "9"]):
                with self.assertRaises(ValueError):
                    resume.main(arguments)


if __name__ == "__main__":
    unittest.main()
