#!/usr/bin/env python3
"""Package application sources, never runtime data or portal credentials."""
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parent
EXCLUDED={'data','tmp','__pycache__','.git','.codex','.agents','node_modules','.pytest_cache','backups'}
def package(destination=None):
 target=Path(destination or ROOT.parent.parent/'devma-suivi-connecte.zip')
 with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as z:
  for p in sorted(ROOT.rglob('*')):
   relative=p.relative_to(ROOT)
   if not p.is_file() or p.is_symlink() or any(part in EXCLUDED for part in relative.parts):continue
   if p.name in {'.DS_Store','config.php','client-portal-secret.json'} or p.name.startswith('.env') or p.suffix in {'.pyc','.sqlite3','.sqlite','.db','.zip','.log'}:continue
   z.write(p,Path('suivi-connecte')/relative)
 with zipfile.ZipFile(target) as z:
  assert z.testzip() is None
  assert not any('/data/' in n or 'client-portal-secret' in n or n.endswith('/config.php') for n in z.namelist())
 print(target)
if __name__=='__main__':package()
