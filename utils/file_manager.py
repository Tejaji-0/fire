"""File management utilities."""

import os
import shutil
from pathlib import Path
from typing import List


class FileManager:
    """Manage file operations."""
    
    def __init__(self, base_dir: str):
        """Initialize file manager."""
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
    
    def ensure_dir(self, path: str):
        """Ensure directory exists."""
        dir_path = self.base_dir / path
        dir_path.mkdir(parents=True, exist_ok=True)
        return dir_path
    
    def clean_old_files(self, pattern: str, keep: int = 10):
        """Clean old files matching pattern."""
        files = sorted(self.base_dir.glob(pattern), key=os.path.getmtime)
        
        for old_file in files[:-keep]:
            old_file.unlink()
            print(f"Removed: {old_file}")
    
    def backup(self, src: str, dst: str):
        """Backup file."""
        src_path = self.base_dir / src
        dst_path = self.base_dir / dst
        
        shutil.copy2(src_path, dst_path)
        print(f"Backed up: {src} -> {dst}")
