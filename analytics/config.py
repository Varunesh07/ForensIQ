import os
from pathlib import Path


def project_root(root=None):
    return Path(root or os.environ.get("FORENSIQ_ROOT") or Path(__file__).resolve().parents[1]).resolve()
