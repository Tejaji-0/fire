import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import resume_independent_holdout as adapter


class AdapterTests(unittest.TestCase):
    def test_initializes_before_resume_and_preserves_protocol(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            processed = root / "processed"
            processed.mkdir()
            protocol = processed / "protocol.json"
            protocol.write_text('{"frozen": true}\n', encoding="utf-8")
            config = {"outputs": {"prepared": "processed", "artifacts": "artifacts"}}
            calls = []
            with (patch.object(adapter, "REPO_ROOT", root),
                  patch.object(adapter, "load_config", return_value=config),
                  patch.object(adapter, "initialize_earth_engine", side_effect=lambda project: calls.append("initialize")),
                  patch.object(adapter, "run", side_effect=lambda *args, **kwargs: calls.append("run") or {"complete": True})):
                adapter.main()
            self.assertEqual(calls, ["initialize", "run"])
            self.assertEqual(protocol.read_text(encoding="utf-8"), '{"frozen": true}\n')


if __name__ == "__main__":
    unittest.main()
