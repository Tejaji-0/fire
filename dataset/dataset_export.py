"""Dataset export utilities."""

import pandas as pd
from pathlib import Path
from typing import Dict


class DatasetExporter:
    """Export datasets in various formats."""
    
    def to_parquet(
        self,
        df: pd.DataFrame,
        path: Path,
        partition_cols: List[str] = None
    ):
        """Export to Parquet format."""
        if partition_cols:
            df.to_parquet(path, partition_cols=partition_cols)
        else:
            df.to_parquet(path)
    
    def to_csv(
        self,
        df: pd.DataFrame,
        path: Path,
        chunksize: int = 100000
    ):
        """Export to CSV in chunks."""
        df.to_csv(path, index=False)
    
    def to_hdf5(
        self,
        df: pd.DataFrame,
        path: Path,
        key: str = 'data'
    ):
        """Export to HDF5 format."""
        df.to_hdf(path, key=key, mode='w')
    
    def to_svm_light(
        self,
        df: pd.DataFrame,
        path: Path,
        target_col: str = 'label'
    ):
        """Export to SVM-light format."""
        from sklearn.datasets import dump_svmlight_file
        
        y = df[target_col].values
        X = df.drop(columns=[target_col]).values
        
        dump_svmlight_file(X, y, path, zero_based=False)

__all__ = ['DatasetBuilder']
