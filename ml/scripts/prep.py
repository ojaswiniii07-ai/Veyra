# GENERATED from notebooks/00_common.ipynb; edit the notebook, not this file.
#!/usr/bin/env python
# coding: utf-8

import io
import os
import threading
import warnings
from contextlib import contextmanager, nullcontext
from pathlib import Path
from PIL import Image, ImageFile, ImageOps
import numpy as np

# Kept for the immutable pHash/audit release only; model code uses load_gray.
JPEG_POLICY = 'jpeg-permissive-v1; all other formats strict; native orientation; Pillow L'
PREP_VERSION = 'veyra-prep-v2'
MODEL_PIXEL_POLICY = PREP_VERSION + '; EXIF upright; high-depth stretch; black alpha matte; conservative rim polarity'
_LOCK = globals().get('_LOCK', threading.RLock())

@contextmanager
def _opened_image(source, *, keep_packed=False):
    """One scoped Pillow decoder. Accept a path, encoded bytes/stream, or Pillow image."""
    with _LOCK, warnings.catch_warnings():
        warnings.simplefilter('error', Image.DecompressionBombWarning)
        before = ImageFile.LOAD_TRUNCATED_IMAGES
        try:
            ImageFile.LOAD_TRUNCATED_IMAGES = False
            obj = io.BytesIO(bytes(source)) if isinstance(source, (bytes, bytearray, memoryview)) else source
            with (nullcontext(obj) if isinstance(obj, Image.Image) else Image.open(obj)) as im:
                ImageFile.LOAD_TRUNCATED_IMAGES = im.format == 'JPEG'
                packed=None
                # Pillow exposes multi-channel 16-bit PNG/TIFF as RGB(A) after discarding low bits.
                # Save the encoded data before load, then still require Pillow's strict decode to succeed.
                if keep_packed and im.format in ('PNG','TIFF') and im.mode in ('RGB','RGBA','LA'):
                    bits=getattr(im,'tag_v2',{}).get(258,())
                    is16=any(';16' in str(t.args) for t in getattr(im,'tile',())) or (isinstance(bits,tuple) and 16 in bits)
                    if is16:
                        fp=getattr(im,'fp',None)
                        if fp is None: raise ValueError('Provide encoded bytes or a path for packed high-depth colour.')
                        at=fp.tell(); fp.seek(0); payload=fp.read(); fp.seek(at)
                        packed=(im.format, int(im.getexif().get(274,1)), payload)
                im.load()
                yield im,packed
        finally:
            ImageFile.LOAD_TRUNCATED_IMAGES = before

def decode_gray(source):
    """Release-v1 audit pixels and source mode for pHashes/probe reproduction, NOT model input."""
    with _opened_image(source) as (im,_):
        return im.convert('L'), im.mode

def _stretch_luminance(values,alpha=None):
    a=np.asarray(values,dtype=np.float64)
    if not np.isfinite(a).all(): raise ValueError('Non-finite high-depth pixels.')
    vals=a if alpha is None else a[np.asarray(alpha)>0]
    if not vals.size: return Image.new('L',(a.shape[1],a.shape[0]))
    lo,hi=float(vals.min()),float(vals.max())
    # A constant field has no range to stretch: map its unsigned 16-bit code instead.
    disp=(a-lo)*(255./(hi-lo)) if hi>lo else a*(255./65535.)
    return Image.fromarray(np.rint(disp).clip(0,255).astype(np.uint8))

def _packed_display(packed):
    import cv2
    fmt,orientation,payload=packed
    a=cv2.imdecode(np.frombuffer(payload,np.uint8),cv2.IMREAD_UNCHANGED)
    if a is None or a.dtype!=np.uint16: raise ValueError('Cannot retain packed 16-bit precision.')
    alpha=None
    if a.ndim==2: luma=a
    elif a.ndim==3 and a.shape[2] in (3,4):
        luma=cv2.cvtColor(a[:,:,:3],cv2.COLOR_BGR2GRAY)
        if a.shape[2]==4: alpha=Image.fromarray(np.rint(a[:,:,3]/257.).astype(np.uint8))
    else: raise ValueError('Unsupported packed high-depth channel layout.')
    gray=_stretch_luminance(luma,alpha)
    # OpenCV applies TIFF orientation itself, including the native 16-bit path; PNG IMREAD_UNCHANGED does not.
    op={2:Image.Transpose.FLIP_LEFT_RIGHT,3:Image.Transpose.ROTATE_180,4:Image.Transpose.FLIP_TOP_BOTTOM,5:Image.Transpose.TRANSPOSE,6:Image.Transpose.ROTATE_270,7:Image.Transpose.TRANSVERSE,8:Image.Transpose.ROTATE_90}.get(orientation)
    if fmt=='PNG' and op is not None:
        gray=gray.transpose(op)
        if alpha is not None: alpha=alpha.transpose(op)
    return gray,alpha

def _display_gray(im):
    """Unassociated luminance plus opacity; keep hidden colours out of the visible intensity range."""
    if im.mode.startswith('I;16') or im.mode in ('I','F'):
        a=np.asarray(im); t=im.info.get('transparency'); alpha=None
        if isinstance(t,(int,float)): alpha=Image.fromarray((a!=t).astype(np.uint8)*255)
        return _stretch_luminance(a,alpha),alpha
    if 'A' in im.getbands() or 'a' in im.getbands() or 'transparency' in im.info:
        rgba = im.convert('RGBA'); return rgba.convert('RGB').convert('L'), rgba.getchannel('A')
    return im.convert('L'), None   # P images use their palette, not their indices.

def _invert_bright_rim(gray):
    a = np.asarray(gray); h, w = a.shape
    if min(h,w) < 8: return False
    dy, dx = max(1,round(h*.05)), max(1,round(w*.05))
    rim = np.concatenate((a[:dy].ravel(), a[-dy:].ravel(), a[dy:-dy,:dx].ravel(), a[dy:-dy,-dx:].ravel()))
    center = a[h//4:h-h//4, w//4:w-w//4]
    return bool(np.mean(rim >= 190) >= .75 and float(np.median(rim)) - float(np.median(center)) >= 35.)

def load_gray(source, *, fix_polarity=True, cfg=None):
    """Model input: EXIF upright, detached 8-bit L, black transparency matte. No source mutation.

    Invert only if at least 75% of the outer 5% rim is >=190/255 and its median
    exceeds the central-half median by >=35. Leave ambiguous or tiny inputs alone.
    This is a raster-display heuristic, not DICOM photometric metadata or a clinical assessment.
    fix_polarity=False is for the 'before' display. cfg=D applies the native padding crop at load.
    A generic load retains its upright crop coordinates for an equivalent later D transform.
    """
    with _opened_image(source,keep_packed=True) as (im,packed):
        oriented=ImageOps.exif_transpose(im)
        gray,alpha=_packed_display(packed) if packed else _display_gray(oriented)
        if gray.size!=oriented.size: raise ValueError('High-depth orientation geometry mismatch.')
        matte = Image.new('L',gray.size) if alpha is not None else None
        visible = Image.composite(gray,matte,alpha) if alpha is not None else gray
        invert = bool(fix_polarity and _invert_bright_rim(visible))
        if invert:
            gray = ImageOps.invert(gray)
            visible = Image.composite(gray,matte,alpha) if alpha is not None else gray
        result = visible.copy(); result.info.clear()
        result.info.update(polarity_inverted=invert, source_mode=im.mode, pixel_policy=MODEL_PIXEL_POLICY)
        # Same 03b release-L predicate; EXIF permutation changes axes, not which pixels qualify.
        # Measure before polarity, alpha/display processing, CLAHE, resize or augmentation.
        result.info.update(_padding_size=oriented.size,_padding_box=padding_box(oriented.convert('L')))
        return _crop_native_padding(result) if cfg is not None and cfg.auto_crop_black_padding else result


from dataclasses import asdict, dataclass, replace
from types import MappingProxyType
from typing import Iterator
import json
import math
import random
import tempfile
import cv2
from PIL import ImageEnhance, ImageFilter

@dataclass(frozen=True)
class PrepConfig:
    clahe: bool = False
    clahe_clip: float = 2.0
    clahe_tile: int = 8
    border_crop_pct: float = 0.0
    border_dropout_p: float = 0.0
    border_dropout_pct: float = 0.10
    rrc_scale: tuple[float, float] | None = None
    img_size: int = 224
    light_aug: bool = True
    rotate_deg: float = 10.0
    scale_range: tuple[float, float] = (0.9, 1.1)
    hflip_p: float = 0.5
    brightness: float = 0.2
    contrast: float = 0.2
    resize_mode: str = 'letterbox'  # explicit in JSON; old configs without the field remain letterboxed
    auto_crop_black_padding: bool = False
    down_up_p: float = 0.0
    down_up_scale: tuple[float,float] = (0.5,1.0)
    aspect_jitter_range: tuple[float,float] | None = None
    black_bar_p: float = 0.0
    black_bar_depth: tuple[float,float] = (0.05,0.15)
    f_mode: bool = False

    def __post_init__(self):
        if type(self.clahe) is not bool or type(self.light_aug) is not bool: raise ValueError('clahe and light_aug must be booleans.')
        if type(self.img_size) is not int or not 1 <= self.img_size <= 2048: raise ValueError('Invalid img_size.')
        if type(self.clahe_tile) is not int or not 1 <= self.clahe_tile <= 256: raise ValueError('Invalid CLAHE tile count.')
        if not (math.isfinite(self.clahe_clip) and self.clahe_clip > 0): raise ValueError('Invalid CLAHE clip limit.')
        for key in ('border_crop_pct','border_dropout_pct'):
            if not 0 <= getattr(self,key) < .5: raise ValueError('The border fraction is per edge and must be in [0,.5).')
        if self.resize_mode not in ('letterbox','stretch') or type(self.auto_crop_black_padding) is not bool: raise ValueError('Invalid resize or padding policy.')
        if self.resize_mode=='letterbox' and (self.auto_crop_black_padding or self.down_up_p or self.black_bar_p or self.aspect_jitter_range is not None): raise ValueError('D geometry operations require direct stretch.')
        if self.resize_mode=='stretch' and (self.border_crop_pct or self.border_dropout_p or self.rrc_scale is not None): raise ValueError('Do not mix native A/B/C crops with the D/F path.')
        for key in ('border_dropout_p','hflip_p','down_up_p','black_bar_p'):
            if not 0 <= getattr(self,key) <= 1: raise ValueError('Invalid probability: '+key)
        if type(self.f_mode) is not bool: raise ValueError('f_mode must be boolean.')
        if not self.f_mode and not (0 <= self.rotate_deg <= 10 and 0 <= self.brightness <= .2 and 0 <= self.contrast <= .2): raise ValueError('Exceeds the light-augmentation limits.')
        for key, lower, upper in [('scale_range',.9,1.1),('rrc_scale',0.,1.),('down_up_scale',.5,1.),('aspect_jitter_range',.85,1.15),('black_bar_depth',.05,.15)]:
            val=getattr(self,key)
            if key in ('rrc_scale','aspect_jitter_range') and val is None: continue
            if not isinstance(val,(tuple,list)) or len(val)!=2: raise ValueError('Expected a pair: '+key)
            lo,hi=map(float,val)
            if not lower<=lo<=hi<=upper or lo<=0: raise ValueError('Invalid range: '+key)
            object.__setattr__(self,key,(lo,hi))  # JSON lists round-trip to immutable tuples.

_A = PrepConfig(clahe=True)
PRESETS = MappingProxyType({'A0': PrepConfig(), 'A': _A, 'B': replace(_A,border_crop_pct=.10),
                           'C': replace(_A,border_dropout_p=.5,border_dropout_pct=.10,rrc_scale=(.6,1.)),
                           'D': replace(_A,resize_mode='stretch',auto_crop_black_padding=True,down_up_p=.3,
                                        down_up_scale=(.5,1.),aspect_jitter_range=(.85,1.15),black_bar_p=.2,black_bar_depth=(.05,.15)),
                           'F': PrepConfig(clahe=True,resize_mode='stretch',f_mode=True,rotate_deg=180.,scale_range=(1.,1.),brightness=.4,contrast=.4)})

def get_preset(name, *, img_size=224):
    if name not in PRESETS: raise ValueError('Preset must be one of A0, A, B, C, D, F.')
    return replace(PRESETS[name], img_size=img_size)

@contextmanager
def staging(path: Path) -> Iterator[Path]:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix='.'+path.name+'.', dir=path.parent)
    os.close(fd); temp = Path(name)
    try:
        yield temp
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)

def _cfg_path(path):
    path=Path(path)
    if path.name=='prep_config.json': return path
    if path.suffix=='.json': raise ValueError('Use a directory or the file prep_config.json.')
    return path/'prep_config.json'

def save_cfg(cfg: PrepConfig, path='.') -> Path:
    dest=_cfg_path(path)
    with staging(dest) as tmp: tmp.write_text(json.dumps(asdict(cfg),indent=2,sort_keys=True,allow_nan=False)+'\n',encoding='utf-8')
    return dest

def load_cfg(path='.') -> PrepConfig:
    return PrepConfig(**json.loads(_cfg_path(path).read_text(encoding='utf-8')))


def black_pad(a):
    h,w=a.shape; dark=a<=12
    def leading(lines):
        stop=np.flatnonzero(~lines)
        return int(stop[0]) if stop.size else len(lines)
    row=dark.mean(axis=1)>=.95; col=dark.mean(axis=0)>=.95
    depth=[leading(v) for v in (row,row[::-1],col,col[::-1])]
    center=a[h//4:h-h//4,w//4:w-w//4]
    flagged=bool((center>32).mean()>=.25 and any(d>=math.ceil(.1*n) for d,n in zip(depth,(h,h,w,w))))
    return flagged,depth


# Crop only qualifying sides, never an entire dark image or an isolated interior line.
# black_pad is the original 03b predicate; the four run lengths are in top,bottom,left,right order.
PADDING_RULE_ID = '03b-native-framing-v1:black-pad'
def padding_box(gray):
    g=_gray_only(gray); w,h=g.size
    flagged,depth=black_pad(np.asarray(g))
    t,b,l,r=[v if flagged and v>=math.ceil(.1*n) else 0 for v,n in zip(depth,(h,h,w,w))]
    if not (l<w-r and t<h-b): raise ValueError('Invalid padding intersection.')
    return (l,t,w-r,h-b)

def _crop_native_padding(g):
    # load_gray measured release-v1 luminance on upright axes BEFORE polarity correction.
    # Do not detect invented black borders on an inverted image, or peel a second layer.
    g=_gray_only(g)
    if g.info.get('_d_cropped_size')==g.size: return g
    roi=g.info.get('_padding_box') if g.info.get('_padding_size')==g.size else None
    if roi is None: roi=padding_box(g)  # callers may also pass a plain native L fixture
    out=g.crop(roi); out.info['_d_cropped_size']=out.size
    return out

def _apply_clahe(g,cfg):
    op=cv2.createCLAHE(clipLimit=cfg.clahe_clip,tileGridSize=(cfg.clahe_tile,cfg.clahe_tile))
    return Image.fromarray(op.apply(np.asarray(g)))

def _stretch_base(gray,cfg):
    g=_crop_native_padding(_gray_only(gray)) if cfg.auto_crop_black_padding else _gray_only(gray)
    side=cfg.img_size
    out=g.resize((side,side),Image.Resampling.BILINEAR)
    return _apply_clahe(out,cfg) if cfg.clahe else out

def _d_resolution_and_aspect(g,cfg,rng):
    # Warp on the already fixed canvas. Resizing stretched data back to its original shape
    # would cancel the aspect perturbation; reflected fill avoids manufacturing a black bar.
    side=g.width; blur=bool(cfg.down_up_p and rng.random()<cfg.down_up_p)
    factor=rng.uniform(*cfg.down_up_scale) if blur else 1.; low=max(1,min(side,round(side*factor)))
    if blur: g=g.resize((low,low),Image.Resampling.BOX).resize((side,side),Image.Resampling.BILINEAR)
    aspect=rng.uniform(*cfg.aspect_jitter_range) if cfg.aspect_jitter_range is not None else 1.
    if aspect!=1.:
        m=np.array([[aspect,0,(1-aspect)*(side-1)*.5],[0.,1.,0.]],dtype=np.float64)
        g=Image.fromarray(cv2.warpAffine(np.asarray(g),m,(side,side),flags=cv2.INTER_LINEAR,borderMode=cv2.BORDER_REFLECT_101))
    return g,dict(down_up=blur,down_up_factor=factor,down_up_pixels=low,aspect_factor=aspect)

def _d_bar(g,cfg,rng):
    # Add a strip rather than overlaying or erasing anatomy. Uniform side, uniform feasible
    # integer depth in [ceil(.05*S),floor(.15*S)]; shrink/paste the WHOLE view opposite it.
    n=g.width; side=None; depth=0
    lo=max(1,math.ceil(cfg.black_bar_depth[0]*n)); hi=min(n-1,math.floor(cfg.black_bar_depth[1]*n))
    if cfg.black_bar_p and rng.random()<cfg.black_bar_p and lo<=hi:
        side=rng.choice(('top','bottom','left','right')); depth=rng.randint(lo,hi)
        w=n-depth if side in ('left','right') else n; h=n-depth if side in ('top','bottom') else n
        canvas=Image.new('L',(n,n),0); canvas.paste(g.resize((w,h),Image.Resampling.BILINEAR),(depth if side=='left' else 0,depth if side=='top' else 0)); g=canvas
    return g,dict(black_bar_side=side,black_bar_px=depth,black_bar_fraction=depth/n)


def _gray_only(gray):
    if not isinstance(gray,Image.Image) or gray.mode!='L': raise TypeError('Expected an 8-bit L image from load_gray.')
    return gray

def _inner_box(size, fraction):
    w,h=size
    # Nearest integer per native edge; retain at least one pixel for tiny inputs.
    dx=min((w-1)//2, math.floor(w*fraction+.5)); dy=min((h-1)//2, math.floor(h*fraction+.5))
    return (dx,dy,w-dx,h-dy)

def _fixed_native(gray,cfg):
    g=_gray_only(gray)
    if cfg.border_crop_pct: g=g.crop(_inner_box(g.size,cfg.border_crop_pct))
    if cfg.clahe:
        g=_apply_clahe(g,cfg)
    return g

def _letterbox(gray,side):
    # Resize to fit; never stretch. Center on a new black square without cropping.
    w,h=gray.size
    if max(w,h)==side: fitted=gray
    else: fitted=gray.resize((max(1,round(w*side/max(w,h))),max(1,round(h*side/max(w,h)))),Image.Resampling.BILINEAR)
    out=Image.new('L',(side,side)); out.paste(fitted,((side-fitted.width)//2,(side-fitted.height)//2)); return out

def preprocess_eval(gray, cfg: PrepConfig):
    """Pure deterministic pixel transform. Returns square RGB PIL bytes before ImageNet scaling."""
    if cfg.resize_mode=='stretch': return _stretch_base(gray,cfg).convert('RGB')
    return _letterbox(_fixed_native(gray,cfg),cfg.img_size).convert('RGB')

def _rrc_window(size, area_range, rng):
    # RandomResizedCrop with native aspect ratio: area is uniform, never sample letterbox padding.
    # Pixel rounding is the only deviation from the requested native area fraction.
    w,h=size; factor=math.sqrt(rng.uniform(*area_range)); cw=max(1,min(w,round(w*factor))); ch=max(1,min(h,round(h*factor)))
    left=rng.randint(0,w-cw); top=rng.randint(0,h-ch); return (left,top,left+cw,top+ch)

def preprocess_train(gray, cfg: PrepConfig, *, rng=None):
    """Train pixels only. Supply a random.Random or integer seed for an isolated repeatable draw.

    D uses native padding crop -> square stretch -> CLAHE -> resolution/aspect jitter -> light block -> optional bar.
    A0/A/B/C: fixed crop -> CLAHE -> light intensity jitter -> native border dropout -> optional
    random resized crop (native aspect) and letterbox -> small affine -> horizontal flip.
    There is no vertical flip. A machine-readable draw record is attached to the RGB image.
    """
    from torchvision.transforms import functional as TF, InterpolationMode
    rng=random if rng is None else random.Random(rng) if isinstance(rng,int) else rng
    stretch=cfg.resize_mode=='stretch'; ddraw={}
    if stretch: g,ddraw=_d_resolution_and_aspect(_stretch_base(gray,cfg),cfg,rng)
    else: g=_fixed_native(gray,cfg)
    w,h=g.size
    brightness=contrast=scale=1.; angle=0.; flipped=False
    if cfg.light_aug:
        brightness=rng.uniform(1-cfg.brightness,1+cfg.brightness); contrast=rng.uniform(1-cfg.contrast,1+cfg.contrast)
        g=ImageEnhance.Contrast(ImageEnhance.Brightness(g).enhance(brightness)).enhance(contrast)
    drop=bool(cfg.border_dropout_p>0 and rng.random()<cfg.border_dropout_p)
    if drop:
        box=_inner_box(g.size,cfg.border_dropout_pct); kept=Image.new('L',g.size); kept.paste(g.crop(box),box[:2]); g=kept
    crop=(0,0,w,h)
    if cfg.rrc_scale is not None:
        crop=_rrc_window(g.size,cfg.rrc_scale,rng); g=g.crop(crop)
    out=g if stretch else _letterbox(g,cfg.img_size)
    if cfg.light_aug:
        angle=rng.uniform(-cfg.rotate_deg,cfg.rotate_deg); scale=rng.uniform(*cfg.scale_range)
        if angle!=0. or scale!=1.: out=TF.affine(out,angle=angle,translate=[0,0],scale=scale,shear=[0.,0.],interpolation=InterpolationMode.BILINEAR,fill=0)
        flipped=rng.random()<cfg.hflip_p
        if flipped: out=ImageOps.mirror(out)
    if stretch:
        out,bar=_d_bar(out,cfg,rng); ddraw.update(bar)
    out=out.convert('RGB'); out.info['prep_draw']=dict(border_dropout=drop,rrc_box=list(crop),native_area_fraction=(crop[2]-crop[0])*(crop[3]-crop[1])/(w*h),rotate_deg=angle,scale=scale,hflip=flipped,brightness=brightness,contrast=contrast,**ddraw)
    return out

def to_tensor(image):
    """Convert grayscale/RGB PIL bytes to float32 [3,H,W] using ImageNet channel means/stds."""
    import torch
    if not isinstance(image,Image.Image) or image.mode not in ('L','RGB'): raise TypeError('Expected an L or RGB Pillow image.')
    a=np.asarray(image.convert('RGB'),dtype=np.float32).transpose(2,0,1)/255.
    mean=np.asarray((.485,.456,.406),np.float32)[:,None,None]; std=np.asarray((.229,.224,.225),np.float32)[:,None,None]
    return torch.from_numpy(np.ascontiguousarray((a-mean)/std))

def preprocess(source, config: PrepConfig=PRESETS['A0']):
    """Compatibility API: deterministic evaluation tensor. For training use preprocess_train then to_tensor."""
    g=source if isinstance(source,Image.Image) and source.mode=='L' and source.info.get('pixel_policy')==MODEL_PIXEL_POLICY else load_gray(source,cfg=config)
    return to_tensor(preprocess_eval(g,config))

def quality_report(gray):
    """Native 0..255 mean/std. Blur = Laplacian variance at 224-px long edge, no pad; lower is softer.
    Fixed engineering flags only, before augmentation: blur <25, std <12 or mean outside [15,240].
    They are not calibrated for diagnosis, do not exclude rows, and do not use labels or cohort statistics.
    """
    g=_gray_only(gray); a=np.asarray(g); w,h=g.size
    ref=g.resize((max(1,round(224*w/max(w,h))),max(1,round(224*h/max(w,h)))),Image.Resampling.BILINEAR)
    blur=float(cv2.Laplacian(np.asarray(ref), cv2.CV_64F).var()); brightness=float(a.mean()); contrast=float(a.std()); reasons=[]
    if blur<25: reasons.append('low_edge_variation')
    if contrast<12: reasons.append('low_contrast')
    if brightness<15 or brightness>240: reasons.append('extreme_brightness')
    return dict(width=w,height=h,blur=blur,blur_laplacian_var=blur,brightness=brightness,contrast=contrast,black_fraction=float((a==0).mean()),white_fraction=float((a==255).mean()),low_quality=bool(reasons),quality_reasons=reasons,polarity_inverted=bool(g.info.get('polarity_inverted',False)))


# This cell is exported by notebook 10 so macOS DataLoader workers can import it under spawn.
# Workers receive only rows pre-authorized by the development manifest; no worker opens any CSV.
CLS_WORKER_CONTRACT = 'development-draw-v1'

class DevelopmentDraws:
    def __init__(self, data_root, rows, prep):
        self.root=Path(data_root).resolve(strict=True); self.rows=rows; self.cfg=PrepConfig(**prep)
    def __len__(self): return len(self.rows)
    def __getitem__(self, task):
        index,draw_seed=task; r=self.rows[index]; rel=Path(r['rel_path']); parts=rel.parts; train=draw_seed>=0
        if (rel.is_absolute() or '..' in parts or len(parts)<4 or parts[0]!='kaggle_multi'
            or {'test','mendeley','augmented'} & {p.casefold() for p in parts}
            or r['dataset']!='kaggle' or r['role']!='binary_development' or not r['group_id']
            or r['label'] not in ('fractured','not_fractured') or r['original_split'] not in ('train','val')
            or parts[-3]!=r['original_split'] or r['split']!=('train' if train else 'val')):
            raise PermissionError('This loader accepts assigned Kaggle development rows only.')
        p=self.root/rel
        if p.resolve(strict=True)!=p: raise PermissionError('Symlinked image paths are not accepted.')
        g=load_gray(p,cfg=self.cfg)
        out=preprocess_train(g,self.cfg,rng=draw_seed) if train else preprocess_eval(g,self.cfg)
        return to_tensor(out)

def cls_worker_init(worker_id):
    # Torch sets CPU workers to one thread. Do not fan out OpenCV threads inside each worker.
    cv2.setNumThreads(1)


# The notebook and backend share exactly the same F preprocessing; gallery/data access is not exported.
def _f_pad_box(g):
    a=np.asarray(_gray_only(g)); h,w=a.shape
    def run(lines,n):
        good=np.asarray([float(x.std())<6. for x in lines]); bad=np.flatnonzero(~good); d=int(bad[0]) if bad.size else len(good)
        return d if d>=math.ceil(.08*n) else 0
    t,b,l,r=run(a,h),run(a[::-1],h),run(a.T,w),run(a.T[::-1],w)
    return (l,t,w-r,h-b) if l<w-r and t<h-b else (0,0,w,h)

def _f_circle(g):
    a=np.asarray(g).copy(); n=a.shape[0]; y,x=np.ogrid[:n,:n]; c=(n-1)/2.; a[(x-c)**2+(y-c)**2>(n/2.)**2]=0
    return Image.fromarray(a)

def _f_eval(gray,cfg):
    g=_gray_only(gray).crop(_f_pad_box(gray)).resize((cfg.img_size,cfg.img_size),Image.Resampling.BILINEAR)
    return _f_circle(_apply_clahe(g,cfg)).convert('RGB')

_preprocess_eval_base=preprocess_eval; _preprocess_train_base=preprocess_train
def preprocess_eval(gray,cfg):
    return _f_eval(gray,cfg) if cfg.f_mode else _preprocess_eval_base(gray,cfg)

def _f_erase(g,rng):
    a=np.asarray(g).copy(); n=a.shape[0]; y,x=np.ogrid[:n,:n]; peripheral=np.maximum(abs(x-(n-1)/2),abs(y-(n-1)/2))>.30*n
    q=np.quantile(a,.99); mask=(a>=q)&peripheral
    # Connected bright peripheral pixels are replaced with the local 15x15 median.
    med=cv2.medianBlur(a,15); a[mask]=med[mask]; return Image.fromarray(a),int(mask.sum())

def preprocess_train(gray,cfg,*,rng=None):
    if not cfg.f_mode:return _preprocess_train_base(gray,cfg,rng=rng)
    from torchvision.transforms import functional as TF, InterpolationMode
    rng=random if rng is None else random.Random(rng) if isinstance(rng,int) else rng; g=_f_eval(gray,cfg).convert('L')
    angle=rng.uniform(0.,360.); g=TF.rotate(g,angle,interpolation=InterpolationMode.BILINEAR,fill=0); flip=rng.random()<.5
    if flip:g=ImageOps.mirror(g)
    erased=0
    if rng.random()<.5:g,erased=_f_erase(g,rng)
    gamma=rng.uniform(.6,1.6); a=np.asarray(g,dtype=np.float32)/255.; g=Image.fromarray(np.rint(255*np.power(a,gamma)).astype(np.uint8))
    bright=rng.uniform(.6,1.4); contrast=rng.uniform(.6,1.4); g=ImageEnhance.Contrast(ImageEnhance.Brightness(g).enhance(bright)).enhance(contrast)
    if rng.random()<.5:g=g.filter(ImageFilter.GaussianBlur(rng.uniform(.1,1.5)))
    if rng.random()<.5:g=Image.fromarray(np.clip(np.asarray(g,dtype=np.float32)+np.random.default_rng(rng.randrange(2**32)).normal(0,rng.uniform(1,8),g.size[::-1]),0,255).astype(np.uint8))
    g=_f_circle(g); out=g.convert('RGB'); out.info['prep_draw']=dict(f_mode=True,rotate_deg=angle,hflip=flip,gamma=gamma,brightness=bright,contrast=contrast,erased_pixels=erased); return out

