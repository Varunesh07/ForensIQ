import os
from pathlib import Path


def project_root(root=None):
    configured_root = root or os.environ.get("FORENSIQ_ROOT")
    if configured_root:
        return Path(configured_root).resolve()

    repository = Path(__file__).resolve().parents[1]
    local_inputs = repository / ".local-data"
    return local_inputs if local_inputs.is_dir() else repository
