"""Download manager for coordinating data acquisition.

Provides centralized download queueing, rate limiting, and
retry management for multi-source data acquisition.
"""

import time
import logging
from pathlib import Path
from typing import List, Dict, Optional, Callable
from dataclasses import dataclass
from concurrent.futures import ThreadPoolExecutor, as_completed
import requests
from tqdm import tqdm


@dataclass
class DownloadTask:
    """Single download task specification."""
    url: str
    output_path: Path
    headers: Optional[Dict] = None
    timeout: int = 300
    retries: int = 3
    description: str = ""


class DownloadManager:
    """
    Centralized download manager with retry and rate limiting.
    
    Features:
        - Concurrent downloads with thread pool
        - Automatic retry with exponential backoff
        - Progress tracking with tqdm
        - Rate limiting between requests
    """
    
    def __init__(
        self,
        max_workers: int = 4,
        delay: float = 0.5,
        cache_dir: Optional[Path] = None
    ):
        """
        Initialize download manager.
        
        Args:
            max_workers: Maximum concurrent downloads
            delay: Delay between requests (seconds)
            cache_dir: Directory for caching downloads
        """
        self.max_workers = max_workers
        self.delay = delay
        self.cache_dir = Path(cache_dir) if cache_dir else None
        self.logger = logging.getLogger(__name__)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'WildfirePrediction/1.0 (Research Project)'
        })
        
        if self.cache_dir:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def download_file(
        self,
        task: DownloadTask,
        progress_callback: Optional[Callable] = None
    ) -> Dict:
        """
        Download single file with retries.
        
        Args:
            task: Download task specification
            progress_callback: Optional progress callback
            
        Returns:
            Dict with status and metadata
        """
        output_path = Path(task.output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Check cache
        if self.cache_dir:
            cache_path = self.cache_dir / output_path.name
            if cache_path.exists():
                cache_path.replace(output_path)
                return {
                    'status': 'cached',
                    'path': output_path,
                    'size': output_path.stat().st_size
                }
        
        for attempt in range(task.retries):
            try:
                time.sleep(self.delay)
                
                response = self.session.get(
                    task.url,
                    headers=task.headers,
                    timeout=task.timeout,
                    stream=True
                )
                response.raise_for_status()
                
                total_size = int(response.headers.get('content-length', 0))
                
                with open(output_path, 'wb') as f:
                    downloaded = 0
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                            downloaded += len(chunk)
                            if progress_callback:
                                progress_callback(downloaded, total_size)
                
                return {
                    'status': 'success',
                    'path': output_path,
                    'size': downloaded
                }
                
            except Exception as e:
                self.logger.warning(
                    f"Download attempt {attempt + 1}/{task.retries} failed: {e}"
                )
                if attempt < task.retries - 1:
                    time.sleep(2 ** attempt)  # Exponential backoff
                else:
                    return {
                        'status': 'failed',
                        'error': str(e),
                        'path': output_path
                    }
        
        return {'status': 'failed', 'path': output_path}
    
    def download_batch(
        self,
        tasks: List[DownloadTask],
        show_progress: bool = True
    ) -> List[Dict]:
        """
        Download multiple files concurrently.
        
        Args:
            tasks: List of download tasks
            show_progress: Show progress bar
            
        Returns:
            List of download results
        """
        results = []
        
        with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
            futures = {
                executor.submit(self.download_file, task): task
                for task in tasks
            }
            
            iterable = as_completed(futures)
            if show_progress:
                iterable = tqdm(
                    iterable,
                    total=len(tasks),
                    desc="Downloading"
                )
            
            for future in iterable:
                result = future.result()
                results.append(result)
                
                if result['status'] == 'failed':
                    self.logger.error(f"Failed: {result.get('error', 'Unknown')}")
        
        return results
    
    def download_with_auth(
        self,
        task: DownloadTask,
        username: str,
        password: str
    ) -> Dict:
        """Download with HTTP Basic Authentication."""
        from requests.auth import HTTPBasicAuth
        
        try:
            response = self.session.get(
                task.url,
                auth=HTTPBasicAuth(username, password),
                timeout=task.timeout,
                stream=True
            )
            response.raise_for_status()
            
            with open(task.output_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    f.write(chunk)
            
            return {
                'status': 'success',
                'path': task.output_path
            }
        except Exception as e:
            return {
                'status': 'failed',
                'error': str(e)
            }


def validate_download(
    filepath: Path,
    expected_size: Optional[int] = None,
    expected_hash: Optional[str] = None
) -> bool:
    """
    Validate downloaded file integrity.
    
    Args:
        filepath: Path to downloaded file
        expected_size: Expected file size in bytes
        expected_hash: Expected MD5 hash
        
    Returns:
        True if file is valid
    """
    import hashlib
    
    if not filepath.exists():
        return False
    
    actual_size = filepath.stat().st_size
    if expected_size and actual_size != expected_size:
        return False
    
    if expected_hash:
        md5_hash = hashlib.md5()
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(4096), b""):
                md5_hash.update(chunk)
        if md5_hash.hexdigest() != expected_hash:
            return False
    
    return True
