"""Row lineage tracking."""

import pandas as pd
import hashlib
from typing import Dict


class RowLineage:
    """Track data lineage for each row."""
    
    def __init__(self):
        pass
    
    def generate_row_hash(self, row: pd.Series) -> str:
        """Generate unique hash for row."""
        content = '|'.join([str(v) for v in row.values])
        return hashlib.md5(content.encode()).hexdigest()
    
    def add_lineage(
        self,
        df: pd.DataFrame,
        source: str,
        version: str
    ) -> pd.DataFrame:
        """Add lineage columns to DataFrame."""
        df = df.copy()
        
        df['row_hash'] = df.apply(self.generate_row_hash, axis=1)
        df['source'] = source
        df['version'] = version
        df['created_at'] = pd.Timestamp.now()
        
        return df
    
    def verify_integrity(
        self,
        df: pd.DataFrame
    ) -> bool:
        """Verify row integrity from hashes."""
        for _, row in df.iterrows():
            stored_hash = row['row_hash']
            computed_hash = self.generate_row_hash(row.drop(['row_hash', 'created_at']))
            if stored_hash != computed_hash:
                return False
        return True
