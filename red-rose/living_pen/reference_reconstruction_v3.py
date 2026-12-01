"""Original bounded reconstruction of a selected user-provided drawing crop.
Contour reconstruction is not semantic character mastery. Optional dependencies:
numpy, opencv-python, Pillow, CairoSVG (system Cairo).
"""
import math, io, hashlib
import numpy as np
import cv2
from PIL import Image
import cairosvg

def ink_polygon(points, width, identity='ink', steps=8):
    p=np.asarray(points,dtype=float)
    if p.ndim!=2 or p.shape[1]!=2 or not 2<=len(p)<=256 or not np.isfinite(p).all() or np.abs(p).max()>4096 or not .1<=width<=100 or not isinstance(identity,str) or not 1<=len(identity)<=128 or type(steps)!=int or not 2<=steps<=16:
        raise ValueError('invalid ink input')
    if (np.linalg.norm(np.diff(p,axis=0),axis=1)<1e-7).any():raise ValueError('duplicate point')
    q=np.vstack([p[0],p,p[-1]]);samples=[]
    for i in range(len(p)-1):
        a,b,c,d=q[i:i+4]
        for u in np.arange(steps)/steps:
            samples.append(.5*((2*b)+(-a+c)*u+(2*a-5*b+4*c-d)*u*u+(-a+3*b-3*c+d)*u**3))
    x=np.vstack([samples,p[-1]]);tangent=np.gradient(x,axis=0);norms=np.linalg.norm(tangent,axis=1)
    if (norms<1e-8).any():raise ValueError('undefined tangent')
    normal=np.column_stack([-tangent[:,1],tangent[:,0]])/norms[:,None]
    rng=np.random.default_rng(int.from_bytes(hashlib.sha256(identity.encode()).digest()[:8],'big'))
    u=np.linspace(0,1,len(x));radius=width*.5*(.10+.90*np.sin(np.pi*u)**.65)*(1+.06*rng.uniform(-1,1,len(x)))
    return np.vstack([x+normal*radius[:,None],(x-normal*radius[:,None])[::-1]]).tolist()

def camera_point(point,camera,depth=1,canvas=(1080,1920)):
    x,y=point;cx,cy,zoom=camera;w,h=canvas
    if not all(math.isfinite(v) for v in (x,y,cx,cy,zoom,depth,w,h)) or not .2<=zoom<=4 or not 0<=depth<=1.4 or min(w,h)<=0:raise ValueError('invalid camera')
    z=1+(zoom-1)*depth
    if z<=0:raise ValueError('invalid depth zoom')
    return (w/2+(x-cx*depth)*z,h/2+(y-cy*depth)*z)

def crop_rgb(im):
    if im.width<16 or im.height<16 or im.width*im.height>4_000_000:raise ValueError('crop outside size budget')
    return np.asarray(im.convert('RGB'),dtype=np.uint8)

def vectorize(im, levels=8, epsilon=.7):
    if type(levels)!=int or not 2<=levels<=32 or not .05<=epsilon<=4:raise ValueError('invalid parameters')
    a=crop_rgb(im);h,w=a.shape[:2];q=Image.fromarray(a).quantize(colors=levels,method=Image.Quantize.MEDIANCUT,dither=Image.Dither.NONE)
    idx=np.asarray(q);palette=np.array(q.getpalette(),dtype=np.uint8).reshape(-1,3);counts=np.bincount(idx.ravel(),minlength=levels)
    bg=int(counts.argmax());parts=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',f'<rect width="{w}" height="{h}" fill="#{bytes(palette[bg]).hex()}"/>'];vertices=0;paths=0
    for k in range(levels):
        if k==bg or counts[k]==0:continue
        mask=np.uint8(idx==k)*255;mask=cv2.resize(mask,None,fx=2,fy=2,interpolation=cv2.INTER_NEAREST)
        contours,_=cv2.findContours(mask,cv2.RETR_TREE,cv2.CHAIN_APPROX_SIMPLE)
        commands=[]
        for c in contours:
            p=cv2.approxPolyDP(c,epsilon*2,True).reshape(-1,2)/2
            if len(p)<3:continue
            vertices+=len(p);paths+=1
            if vertices>350000:raise ValueError('vertex budget exceeded')
            commands.append('M'+' L'.join(f'{x:.2f},{y:.2f}' for x,y in p)+' Z')
        if commands:parts.append(f'<path fill="#{bytes(palette[k]).hex()}" fill-rule="evenodd" d="{" ".join(commands)}"/>')
    parts.append('</svg>');return ''.join(parts),{'paths':paths,'vertices':vertices,'levels':levels,'epsilon':epsilon}

def raster(svg):
    return Image.open(io.BytesIO(cairosvg.svg2png(bytestring=svg.encode('utf8')))).convert('RGB')

def compare(reference,rendered):
    a=crop_rgb(reference);b=crop_rgb(rendered)
    if a.shape!=b.shape:raise ValueError('different image sizes')
    gray=lambda x:cv2.cvtColor(x,cv2.COLOR_RGB2GRAY)
    x,y=gray(a),gray(b);e1=cv2.Canny(x,45,110)>0;e2=cv2.Canny(y,45,110)>0
    kernel=np.ones((5,5),np.uint8);d1=cv2.dilate(e1.astype('uint8'),kernel)>0;d2=cv2.dilate(e2.astype('uint8'),kernel)>0
    precision=float((e2&d1).sum()/max(1,e2.sum()));recall=float((e1&d2).sum()/max(1,e1.sum()));f1=2*precision*recall/max(1e-10,precision+recall)
    mae=float(np.abs(a.astype(float)-b).mean()/255);return {'mae':mae,'edge_f1_2px':f1,'loss':mae+.15*(1-f1)}

def study(im):
    attempts=[];best=None
    for levels,eps in [(3,2.5),(5,1.3),(8,.85),(12,.5),(20,.25)]:
        svg,info=vectorize(im,levels,eps);m=compare(im,raster(svg));r={**info,**m};attempts.append(r)
        if best is None or m['loss']<best[0]['loss']:best=(r,svg)
    return best[1],{'attempts':attempts,'best':best[0],'improvement':attempts[0]['loss']-best[0]['loss'],'semantic_character_mastery':False,'visual_review':'required'}

def solve_elbow(shoulder, wrist, upper, fore, side=1):
    a=np.asarray(shoulder,dtype=float);b=np.asarray(wrist,dtype=float)
    if a.shape!=(2,) or b.shape!=(2,) or not np.isfinite([a,b]).all() or not 0<upper<=1000 or not 0<fore<=1000 or side not in (-1,1):raise ValueError('invalid rig')
    v=b-a;d=float(np.linalg.norm(v))
    if d<1e-8 or d>upper+fore+1e-9 or d<abs(upper-fore)-1e-9:raise ValueError('unreachable wrist')
    u=v/d;along=(upper**2-fore**2+d*d)/(2*d);h=math.sqrt(max(0,upper**2-along**2))
    return tuple(a+along*u+side*h*np.array([-u[1],u[0]]))
