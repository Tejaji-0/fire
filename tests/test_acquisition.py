"""Test suite for acquisition module."""

import pytest
import pandas as pd
from acquisition import POWERDownloader, GridMETDownloader


class TestPOWERDownloader:
    """Tests for NASA POWER downloader."""
    
    def test_init(self, tmp_path):
        """Test initialization."""
        dl = POWERDownloader(tmp_path)
        assert dl.output_dir == tmp_path


class TestGridMETDownloader:
    """Tests for GridMET downloader."""
    
    def test_init(self, tmp_path):
        """Test initialization."""
        dl = GridMETDownloader(tmp_path)
        assert dl.output_dir == tmp_path
