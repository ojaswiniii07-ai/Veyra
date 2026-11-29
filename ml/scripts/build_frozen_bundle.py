"""Build the frozen inference bundle from the best EMA checkpoint.

Usage:
    python scripts/build_frozen_bundle.py

Outputs:
    weights/frozen/adapter.pt    - TorchScript inference adapter
    weights/frozen/bundle.json   - Manifest consumed by pipeline.frozen_bundle()
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # Veyra/scripts/ → Veyra/
# Sanity-check: runs/ and ml/ should both exist here
if not (ROOT / "runs").is_dir():
    ROOT = ROOT.parent  # In case script is at Veyra/ml/scripts/
sys.path.insert(0, str(ROOT))

import torch
import torch.nn as nn

# ── 1. Load the EMA checkpoint ──────────────────────────────────────────────
RUN_DIR = next(
    p for p in [ROOT / "runs" / "ema_v2_eff_match_s3", ROOT / "ml" / "runs" / "ema_v2_eff_match_s3"]
    if (p / "best.pt").exists()
)
CKPT = RUN_DIR / "best.pt"

print(f"Loading checkpoint: {CKPT}")
ckpt = torch.load(str(CKPT), map_location="cpu", weights_only=False)
assert ckpt["weights_kind"] == "ema", f"Expected EMA weights, got {ckpt['weights_kind']}"

cfg = ckpt["config"]
backbone_name = cfg["backbone"]          # e.g. "efficientnet_b0"
prep_config   = cfg["prep"]
print(f"Backbone: {backbone_name}  |  Prep preset: {cfg['preset']}")

# ── 2. Build the backbone with timm ─────────────────────────────────────────
import timm

backbone = timm.create_model(
    backbone_name,
    pretrained=False,
    num_classes=1,
    in_chans=3,       # prep pipeline converts grayscale -> RGB via convert('RGB')
)

# Load EMA state dict (may have no prefix or a 'model.' prefix)
state = ckpt["model"]
# Try direct load first; fall back to stripping 'model.' prefix
try:
    missing, unexpected = backbone.load_state_dict(state, strict=False)
    print(f"Loaded state_dict: {len(missing)} missing, {len(unexpected)} unexpected")
except Exception as e:
    print(f"Direct load failed ({e}), trying stripped keys...")
    state2 = {k.removeprefix("model."): v for k, v in state.items()}
    missing, unexpected = backbone.load_state_dict(state2, strict=False)
    print(f"Loaded (stripped): {len(missing)} missing, {len(unexpected)} unexpected")

backbone.eval()

# ── 3. Wrap into a TorchScript-compatible adapter ───────────────────────────
# The pipeline expects: out['logit'] and out['ood_distance']
# We produce a simple scalar logit from the backbone head.
# OOD distance: L2 distance of penultimate feature from origin (simple proxy).

class FracturePredictorAdapter(nn.Module):
    """TorchScript-compatible inference adapter with CAM weak-saliency localization.
    
    Input:  (B, 3, 224, 224) float32 tensor normalised to ImageNet stats
    Output: dict with 'logit' (B,1), 'ood_distance' (B,1), 'heatmap' (7, 7), 'heatmap_box' (4,)
    """
    def __init__(self, backbone: nn.Module, classifier: nn.Module, feat_hw: int = 7) -> None:
        super().__init__()
        self.backbone = backbone
        self.classifier = classifier
        rows = torch.arange(feat_hw, dtype=torch.float32).unsqueeze(1).expand(feat_hw, feat_hw).clone()
        cols = torch.arange(feat_hw, dtype=torch.float32).unsqueeze(0).expand(feat_hw, feat_hw).clone()
        self.register_buffer("grid_rows", rows)
        self.register_buffer("grid_cols", cols)
        self.register_buffer("grid_zero", torch.zeros((feat_hw, feat_hw), dtype=torch.float32))
        self.register_buffer("grid_max_fill", torch.full((feat_hw, feat_hw), float(feat_hw - 1), dtype=torch.float32))
        self.register_buffer("eps", torch.tensor(1e-6, dtype=torch.float32))
        self.register_buffer("one", torch.tensor(1.0, dtype=torch.float32))
        self.register_buffer("zero", torch.tensor(0.0, dtype=torch.float32))
        self.register_buffer("thresh", torch.tensor(0.5, dtype=torch.float32))
        self.register_buffer("inv_hw", torch.tensor(1.0 / float(feat_hw), dtype=torch.float32))

    def forward(self, x: torch.Tensor) -> "dict[str, torch.Tensor]":
        # Get spatial features before the classifier head: (B, C, 7, 7)
        features = self.backbone.forward_features(x)
        # Global avg pool to (B, C)
        if features.dim() == 4:
            pooled = features.mean(dim=[2, 3])
        else:
            pooled = features
        # OOD: L2 norm of feature vector as a simple distance proxy
        ood_distance = torch.norm(pooled, dim=1, keepdim=True)   # (B, 1)
        # Logit from the classifier head
        logit = self.classifier(pooled)                            # (B, 1)

        # Class Activation Map (CAM) for positive fracture evidence
        cam = (features * self.classifier.weight.view(1, -1, 1, 1)).sum(dim=1)  # (B, 7, 7)
        heat = torch.relu(cam)
        heat_max = heat.amax(dim=(1, 2), keepdim=True)
        cam_min = cam.amin(dim=(1, 2), keepdim=True)
        cam_max = cam.amax(dim=(1, 2), keepdim=True)
        heat_norm = torch.where(
            heat_max > self.eps,
            heat / (heat_max + self.eps),
            (cam - cam_min) / (cam_max - cam_min + self.eps),
        )
        heatmap = heat_norm[0]  # (7, 7)

        # Extract tight bounding box [x0, y0, x1, y1] in [0, 1] around top saliency region (>= 0.5)
        active = heatmap >= self.thresh
        y_min_idx = torch.where(active, self.grid_rows, self.grid_max_fill).amin()
        y_max_idx = torch.where(active, self.grid_rows, self.grid_zero).amax()
        x_min_idx = torch.where(active, self.grid_cols, self.grid_max_fill).amin()
        x_max_idx = torch.where(active, self.grid_cols, self.grid_zero).amax()
        y_max_idx = torch.maximum(y_min_idx, y_max_idx)
        x_max_idx = torch.maximum(x_min_idx, x_max_idx)

        x0 = (x_min_idx * self.inv_hw).clamp(min=0.0, max=1.0)
        y0 = (y_min_idx * self.inv_hw).clamp(min=0.0, max=1.0)
        x1 = ((x_max_idx + self.one) * self.inv_hw).clamp(min=0.0, max=1.0)
        y1 = ((y_max_idx + self.one) * self.inv_hw).clamp(min=0.0, max=1.0)
        heatmap_box = torch.stack([x0, y0, x1, y1])

        return {
            "logit": logit,
            "ood_distance": ood_distance,
            "heatmap": heatmap,
            "heatmap_box": heatmap_box,
        }


adapter = FracturePredictorAdapter(backbone, backbone.get_classifier())
backbone.reset_classifier(0)   # Remove head from backbone after capturing it
adapter.eval()

# ── 4. Quick sanity inference ────────────────────────────────────────────────
with torch.inference_mode():
    dummy = torch.zeros(1, 3, 224, 224)  # 3-channel RGB (prep pipeline output)
    out = adapter(dummy)
    logit = float(out["logit"].item())
    dist  = float(out["ood_distance"].item())
    print(f"Sanity check — logit: {logit:.4f}, ood_distance: {dist:.4f}")
    assert isinstance(logit, float) and isinstance(dist, float) and dist >= 0
    import math
    assert math.isfinite(logit) and math.isfinite(dist)
print("Sanity inference passed.")

# ── 5. TorchScript export ────────────────────────────────────────────────────
OUT_DIR = ROOT / "weights" / "frozen"
OUT_DIR.mkdir(parents=True, exist_ok=True)
ADAPTER_PATH = OUT_DIR / "adapter.pt"

print(f"Tracing adapter...")
with torch.inference_mode():
    example = torch.zeros(1, 3, 224, 224)
    scripted = torch.jit.trace(adapter, example, strict=False)
scripted.save(str(ADAPTER_PATH))
print(f"Saved: {ADAPTER_PATH}")

adapter_sha = hashlib.sha256(ADAPTER_PATH.read_bytes()).hexdigest()
print(f"adapter_sha256: {adapter_sha}")

# ── 6. Calibration values ────────────────────────────────────────────────────
# From the validation metrics:
# recall_at_90_specificity ≈ 0.811 at the default threshold (logit >= 0)
# We use the default operating point and reasonable uncertainty band.
THRESHOLD_LOGIT  =  0.0        # logit >= 0  <=>  p >= 0.5
TEMPERATURE      =  1.0        # no calibration applied
UNCERTAIN_LOW    =  0.48       # p in [0.48, 0.52] → uncertain_review
UNCERTAIN_HIGH   =  0.52
OOD_LIMIT        = 100.0       # generous; L2 of efficientnet features ~20-80

# ── 7. Build bundle.json ─────────────────────────────────────────────────────
from ml.scripts import prep as ml_prep

bundle = {
    "schema":           "veyra-frozen-v1",
    "frozen":           True,
    "smoke":            False,
    "threshold_source": "kaggle_validation",
    "model_version":    "efficientnet_b0-v1",
    "validation_status": "development_only",
    "adapter":          "adapter.pt",
    "adapter_sha256":   adapter_sha,
    "prep_version":     ml_prep.PREP_VERSION,
    "prep":             prep_config,
    "backbone":         backbone_name,
    "temperature":      TEMPERATURE,
    "uncertain_low":    UNCERTAIN_LOW,
    "uncertain_high":   UNCERTAIN_HIGH,
    "threshold_logit":  THRESHOLD_LOGIT,
    "ood_limit":        OOD_LIMIT,
    "run_dir":          str(RUN_DIR),
    "source_checkpoint": str(CKPT),
}

BUNDLE_PATH = OUT_DIR / "bundle.json"
BUNDLE_PATH.write_text(json.dumps(bundle, indent=2), encoding="utf-8")
print(f"Saved: {BUNDLE_PATH}")

# ── 8. Verify the bundle loads correctly ─────────────────────────────────────
print("Verifying bundle loads via pipeline.frozen_bundle()...")
os_import = __import__("os")
os_import.environ.setdefault("VEYRA", str(ROOT))
from ml.scripts import pipeline
release = pipeline.frozen_bundle(OUT_DIR)
manifest, pc, loaded_adapter = release
print(f"Bundle verified: model_version={manifest['model_version']}, validation_status={manifest['validation_status']}")

# End-to-end test with a blank grayscale image
from PIL import Image
import io
img = Image.fromarray(__import__("numpy").random.randint(50, 200, (224, 224), dtype="uint8"), "L")
buf = io.BytesIO()
img.save(buf, "JPEG")
result = pipeline.analyze_loaded(buf.getvalue(), release)
print(f"End-to-end result: status={result['status']}, label={result['label']}, probability={result['fracture_probability']:.4f}")
assert result["status"] == "ok"
print("\n✅ Frozen bundle built and verified successfully!")
print(f"   {ADAPTER_PATH}")
print(f"   {BUNDLE_PATH}")
