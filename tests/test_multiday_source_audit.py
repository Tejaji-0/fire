import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
class MultidaySourceAuditTests(unittest.TestCase):
 def test_claim_boundaries(self):
  text=(ROOT/'MULTIDAY_IGNITION_SOURCE_AUDIT_V1.md').read_text()
  self.assertIn('1.4 TB',text);self.assertIn('2023-04-14',text);self.assertIn('redirects to ICPSR authentication',text);self.assertIn('not be called ignition time',text);self.assertIn('90/90 target remains unchanged and',text)
if __name__=='__main__':unittest.main()