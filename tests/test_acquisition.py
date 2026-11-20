import pytest
import pandas as pd
from acquisition import POWERDownloader, GridMETDownloader
class TestPOWERDownloader:
    def test_init(self, tmp_path):
        dl = POWERDownloader(tmp_path)
        assert dl.output_dir == tmp_path
class TestGridMETDownloader:
    def test_init(self, tmp_path):
        dl = GridMETDownloader(tmp_path)
        assert dl.output_dir == tmp_path