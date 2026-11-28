# GENERATED from notebooks/00_common.ipynb; edit the notebook, not this file.
#!/usr/bin/env python
# coding: utf-8

import os
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")  # before torch/device discovery
from pathlib import Path

def _project_root() -> Path:
    env=os.environ.get('VEYRA')
    if env is not None:
        if not env.strip(): raise ValueError('VEYRA must name the project directory.')
        return Path(env).expanduser().resolve()
    here=Path.cwd().resolve(); locations=[]
    if '__file__' in globals(): locations.append(Path(__file__).resolve().parent.parent)
    for p in [*locations,here,*here.parents]:
        if (p/'notebooks').is_dir() and (p/'data').is_dir(): return p
    raise FileNotFoundError('Cannot locate Veyra; set VEYRA to its checkout.')
ROOT=_project_root(); DATA=ROOT/'data'; META=ROOT/'meta'; RUNS=ROOT/'runs'; REPORTS=ROOT/'reports'; WEIGHTS=ROOT/'weights'
SPLITS_VERSION=os.environ.get('VEYRA_SPLITS_VERSION','v2')
if SPLITS_VERSION not in ('v1','v2'):raise ValueError('SPLITS_VERSION must be v1 or v2.')
DEFAULT_SEED=42
SEED=globals().get('SEED',DEFAULT_SEED)
def _device_info() -> tuple[str, str | None]:
    try:
        import torch
    except ModuleNotFoundError as exc:
        if exc.name != "torch":  # An installed but broken PyTorch must not look usable.
            raise
        return "cpu", None
    if torch.cuda.is_available():
        return "cuda", str(torch.__version__)
    mps = getattr(torch.backends, "mps", None)
    if mps is not None and mps.is_available():
        return "mps", str(torch.__version__)
    return "cpu", str(torch.__version__)
DEVICE,TORCH_VERSION=_device_info()

