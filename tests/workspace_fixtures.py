"""Synthetic integration fixtures. Never create a release manifest, fetch weights or contact a provider."""
import io
from contextlib import contextmanager
from unittest.mock import patch
from PIL import Image


def synthetic_png():
    out = io.BytesIO()
    image = Image.linear_gradient('L').resize((96, 96))
    image.save(out, format='PNG')
    return out.getvalue()


@contextmanager
def synthetic_adapter(*, with_boxes=False):
    """Only the weight loader is substituted; preprocessing, Torch forward, policy and templates are real."""
    import torch
    from ml.scripts import prep
    from app.services import workspace as service
    class Probe(torch.nn.Module):
        def forward(self, x):
            assert x.shape == (1, 3, 32, 32) and torch.isfinite(x).all()
            output = {'logit': x.mean().reshape(1) * 0 + 1, 'ood_distance': x.new_tensor([0.1])}
            if with_boxes:
                output.update(heatmap=x[0, 0], heatmap_box=x.new_tensor([.1, .2, .5, .6]))
            return output
    # Synthetic calibration in memory only; not a deployable or clinically trained model.
    manifest = dict(temperature=1, threshold_logit=0, uncertain_low=.45, uncertain_high=.55,
                    ood_limit=2, adapter_sha256='0'*64, model_version='synthetic-v1')
    with patch.object(service, '_bundle', return_value=(manifest, prep.PrepConfig(img_size=32), Probe().eval())):
        yield
