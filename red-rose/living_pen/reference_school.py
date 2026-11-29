"""Abstract palette and proportion synthesis; no fetching or copying source shapes."""
import math
import numpy as np
from PIL import Image


def reference_palette(image, colors=5):
    if not isinstance(image,Image.Image) or image.width*image.height>4_000_000:
        raise ValueError("invalid reference image or budget")
    if type(colors) is not int or not 2<=colors<=12:
        raise ValueError("colors must be 2..12")
    rgb=image.convert("RGB")
    rgb.thumbnail((128,128))
    q=rgb.quantize(colors=colors,method=Image.Quantize.MEDIANCUT)
    palette=q.getpalette()
    counts=sorted(q.getcolors(),key=lambda v:(-v[0],v[1]))
    total=rgb.width*rgb.height
    return [{"rgb":palette[3*i:3*i+3],"fraction":n/total} for n,i in counts]


def synthesize_ratios(samples, weights=None):
    """Combine user-supplied measured abstract ratios, not actual source geometry."""
    if not isinstance(samples,list) or not 2<=len(samples)<=64:
        raise ValueError("need 2..64 reference measurements")
    if not all(isinstance(s,dict) for s in samples): raise ValueError("expected mappings")
    keys=set(samples[0])
    if not keys or len(keys)>64 or any(set(s)!=keys for s in samples):
        raise ValueError("reference measurements must use identical named ratios")
    def checked(v):
        if type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=1:
            raise ValueError("ratios/weights must be normalized")
        return v
    values=np.array([[checked(s[k]) for k in sorted(keys)] for s in samples])
    if weights is None: weights=[1]*len(samples)
    if not isinstance(weights,list) or len(weights)!=len(samples): raise ValueError("invalid weights")
    w=np.array([checked(v) for v in weights])
    if w.sum()<=0: raise ValueError("zero weights")
    result=np.average(values,axis=0,weights=w)
    return dict(zip(sorted(keys),result.tolist()))
