"""Validate and extract only the SQLite member from the authenticated FPA-FOD ZIP."""
from __future__ import annotations
import hashlib,json,sqlite3,zipfile
from pathlib import Path,PurePosixPath

ROOT=Path(__file__).resolve().parents[1];CONFIG=ROOT/'config/fpa_fod_pilot_v1.json'
def sha256(path):
 d=hashlib.sha256()
 with path.open('rb') as s:
  for block in iter(lambda:s.read(1024*1024),b''):d.update(block)
 return d.hexdigest()
def main():
 c=json.loads(CONFIG.read_text());archive=ROOT/c['archive'];raw=ROOT/c['raw_root'];raw.mkdir(parents=True,exist_ok=True)
 if not archive.exists():raise FileNotFoundError(archive)
 try:z=zipfile.ZipFile(archive)
 except zipfile.BadZipFile as error:raise ValueError('FPA-FOD archive is incomplete or invalid') from error
 with z:
  bad=z.testzip()
  if bad:raise ValueError(f'ZIP CRC failure: {bad}')
  members=[item for item in z.infolist() if item.filename.lower().endswith(('.sqlite','.sqlite3','.db'))]
  if len(members)!=1:raise ValueError(f'Expected one SQLite member, found {len(members)}')
  member=members[0];name=PurePosixPath(member.filename)
  if name.is_absolute() or '..' in name.parts:raise ValueError('Unsafe ZIP member path')
  output=raw/name.name
  with z.open(member) as source,output.open('wb') as target:
   for block in iter(lambda:source.read(1024*1024),b''):target.write(block)
 with sqlite3.connect(f'file:{output.resolve().as_posix()}?mode=ro',uri=True) as connection:
  tables=[row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
  integrity=connection.execute('PRAGMA integrity_check').fetchone()[0]
 if integrity!='ok':raise ValueError(f'SQLite integrity failure: {integrity}')
 manifest={'version':c['experiment_id'],'archive':archive.name,'archive_bytes':archive.stat().st_size,'archive_sha256':sha256(archive),'sqlite':output.name,'sqlite_bytes':output.stat().st_size,'sqlite_sha256':sha256(output),'tables':tables,'sqlite_integrity':integrity,'acceptance_2024_accessed':False,'acceptance_2025_accessed':False,'south_africa_reused':False}
 (raw/'source_manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n');print(json.dumps(manifest,indent=2))
if __name__=='__main__':main()