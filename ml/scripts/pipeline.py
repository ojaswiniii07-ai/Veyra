# GENERATED from notebooks/08_pipeline.ipynb; edit the notebook, not this file.
#!/usr/bin/env python
# coding: utf-8

from pathlib import Path
from functools import lru_cache
import hashlib, json, math, re
import numpy as np
import torch
try:
    from . import config as backend_config, prep as backend_prep
except ImportError:  # also supports PYTHONPATH=scripts; from pipeline import analyze
    import config as backend_config
    import prep as backend_prep

@lru_cache(maxsize=2)
def _load_adapter(path, size, mtime, expected_sha):
    p=Path(path)
    if hashlib.sha256(p.read_bytes()).hexdigest()!=expected_sha: raise ValueError('Frozen model checksum mismatch.')
    return torch.jit.load(str(p),map_location=backend_config.DEVICE).eval()

def _unique_fields(pairs):
    fields=dict(pairs)
    if len(fields)!=len(pairs): raise ValueError('Duplicate frozen manifest field.')
    return fields

def _validate_provenance(b):
    if b.get('validation_status') not in ('development_only','sealed_test_evaluated'):
        raise ValueError('Missing or invalid frozen validation_status.')
    version=b.get('model_version')
    if not isinstance(version,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+-]{0,49}',version):
        raise ValueError('Missing or invalid frozen model_version.')

def frozen_bundle(bundle_dir=None):
    root=Path(bundle_dir or backend_config.WEIGHTS/'frozen').resolve(); manifest=root/'bundle.json'
    if not manifest.is_file(): raise FileNotFoundError('No frozen bundle. Do not serve a smoke checkpoint.')
    b=json.loads(manifest.read_text(encoding='utf-8'),object_pairs_hook=_unique_fields)
    if not isinstance(b,dict) or b.get('frozen') is not True or b.get('smoke') is not False or b.get('threshold_source')!='kaggle_validation' or b.get('schema')!='veyra-frozen-v1': raise ValueError('Expected a frozen non-smoke bundle with validation-only thresholds.')
    _validate_provenance(b)  # Every manifest read, including adapter cache hits.
    p=(root/b['adapter']).resolve()
    if not p.is_relative_to(root) or not p.is_file(): raise ValueError('Missing or invalid frozen inference adapter.')
    t,lo,hi,cut,d=(float(b[k]) for k in ('temperature','uncertain_low','uncertain_high','threshold_logit','ood_limit'))
    if not all(map(math.isfinite,(t,lo,hi,cut,d))) or not (t>0 and 0<=lo<hi<=1 and d>=0): raise ValueError('Invalid frozen calibration/OOD settings.')
    if b.get('prep_version')!=backend_prep.PREP_VERSION: raise ValueError('Frozen bundle preprocessing version mismatch.')
    pc=backend_prep.PrepConfig(**b['prep']); stat=p.stat(); adapter=_load_adapter(str(p),stat.st_size,stat.st_mtime_ns,b['adapter_sha256'])
    return b,pc,adapter

def _analyze_core(source, *, bundle_dir=None):
    '''Research-only inference on one image. No diagnosis, fabricated confidence, or smoke-weight fallback.'''
    try: release=frozen_bundle(bundle_dir)
    except FileNotFoundError: return {'status':'not_ready','reason':'frozen_bundle_missing','research_only':True,'model_version':None}
    return analyze_loaded(source, release)

def analyze_loaded(source, release, *, include_heatmap=True):
    '''Infer with one trusted snapshot returned by frozen_bundle. Never accept a release from an HTTP client.'''
    b,pc,adapter=release
    g=backend_prep.load_gray(source); x=backend_prep.to_tensor(backend_prep.preprocess_eval(g,pc)).unsqueeze(0).to(backend_config.DEVICE)
    with torch.inference_mode(): out=adapter(x)
    logit=float(out['logit'].reshape(-1).item()); distance=float(out['ood_distance'].reshape(-1).item()); t=float(b['temperature'])
    if not math.isfinite(logit) or not math.isfinite(distance) or distance<0: raise ValueError('Non-finite or invalid adapter output.')
    p=float(torch.sigmoid(torch.tensor(logit/t,dtype=torch.float64)).item()); operating=logit>=float(b['threshold_logit'])
    label='out_of_distribution' if distance>float(b['ood_limit']) else 'uncertain' if float(b['uncertain_low'])<=p<=float(b['uncertain_high']) else 'fracture_detected' if operating else 'no_fracture_detected'
    result=dict(status='ok',research_only=True,model_version=b['model_version'],label=label,fracture_probability=p,logit=logit,ood_distance=distance,quality=backend_prep.quality_report(g),localization=None)
    if label=='fracture_detected' and 'heatmap' in out:
        heat=out['heatmap'].detach().float().cpu().squeeze().numpy()
        if heat.ndim!=2 or not np.isfinite(heat).all(): raise ValueError('Invalid frozen localization map.')
        if 'heatmap_box' in out:
            box=out['heatmap_box'].detach().cpu().reshape(-1).tolist()
            if len(box)!=4 or not all(0<=v<=1 for v in box) or not (box[0]<box[2] and box[1]<box[3]): raise ValueError('Invalid native-image relative box.')
        else: box=None
        result['localization']=dict(kind='weak_saliency',relative_native_xyxy=box)
        if include_heatmap: result['localization']['heatmap']=heat.tolist()
    return result


def analyze(source, *, bundle_dir=None, with_explanation=False):
    """Run the unchanged image pipeline; opt in to a separate plain-language report."""
    result = _analyze_core(source, bundle_dir=bundle_dir)
    if with_explanation:
        if __package__:
            from .llm_report import explain
        else:
            from llm_report import explain
        result['explanation'] = explain(result)
    return result

