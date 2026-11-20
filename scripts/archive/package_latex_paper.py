"""Create a deterministic, self-contained Overleaf ZIP for the ISEF paper."""
from __future__ import annotations
import hashlib,json,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];SOURCE=ROOT/'paper/isef_latex';OUTPUT=ROOT/'submission/ISEF_LATEX_OVERLEAF.zip'
def sha256(path):
 d=hashlib.sha256()
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):d.update(block)
 return d.hexdigest()
def main():
 files=[SOURCE/name for name in ('main.tex','README.md','ABSTRACT.txt','generated_stats.json')];files+=sorted((SOURCE/'figures').glob('*.png'));manifest={path.relative_to(SOURCE).as_posix():{'bytes':path.stat().st_size,'sha256':sha256(path)} for path in files};manifest_bytes=(json.dumps({'main':'main.tex','files':manifest},indent=2,sort_keys=True)+'\n').encode();OUTPUT.parent.mkdir(parents=True,exist_ok=True)
 with zipfile.ZipFile(OUTPUT,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
  for path in files:archive.write(path,path.relative_to(SOURCE).as_posix())
  archive.writestr('OVERLEAF_MANIFEST.json',manifest_bytes)
 with zipfile.ZipFile(OUTPUT) as archive:
  if archive.testzip():raise ValueError('Overleaf ZIP CRC failure')
 print(json.dumps({'output':str(OUTPUT),'files':len(files)+1,'bytes':OUTPUT.stat().st_size,'sha256':sha256(OUTPUT)},indent=2))
if __name__=='__main__':main()