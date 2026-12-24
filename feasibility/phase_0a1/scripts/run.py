"""Offline rebuild in dependency order. Never run Phase 0A scripts."""
from pathlib import Path
import subprocess,sys
scripts=Path(__file__).resolve().parent
for name in ['recover','diagnostics','review','scope','figures']:
 subprocess.run([sys.executable,'-X','utf8',str(scripts/(name+'.py'))],check=True)
