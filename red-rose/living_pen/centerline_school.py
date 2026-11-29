"""Original line-art centerline tracing using bounded binary thinning and native nib strokes."""
import math
import numpy as np
from PIL import Image
from .description_plan import compile_plan


def _thin(mask):
    a=np.pad(mask.astype(np.uint8),1)
    for _ in range(256):
        changed=False
        for phase in (0,1):
            c=a[1:-1,1:-1]
            p=[a[:-2,1:-1],a[:-2,2:],a[1:-1,2:],a[2:,2:],a[2:,1:-1],a[2:,:-2],a[1:-1,:-2],a[:-2,:-2]]
            n=sum(p)
            trans=sum((p[i]==0)&(p[(i+1)%8]==1) for i in range(8))
            if phase==0: ok=(p[0]*p[2]*p[4]==0)&(p[2]*p[4]*p[6]==0)
            else: ok=(p[0]*p[2]*p[6]==0)&(p[0]*p[4]*p[6]==0)
            remove=(c==1)&(n>=2)&(n<=6)&(trans==1)&ok
            if remove.any(): c[remove]=0; changed=True
        if not changed: return a[1:-1,1:-1].astype(bool)
    raise ValueError('thinning exceeded iteration budget')


def centerline_plan(image, threshold=128, segment=20):
    import cv2
    if not isinstance(image,Image.Image) or type(threshold) is not int or not 0<=threshold<=255 or type(segment) is not int or not 8<=segment<=64:
        raise ValueError('invalid centerline input')
    w,h=image.size
    if not 2<=w<=1024 or not 2<=h<=1024 or w*h>500_000:
        raise ValueError('centerline canvas outside budget')
    rgba=image.convert('RGBA')
    gray=np.asarray(Image.alpha_composite(Image.new('RGBA',rgba.size,'white'),rgba).convert('L'))
    mask=gray<=threshold
    sk=_thin(mask)
    dist=cv2.distanceTransform(np.pad(mask.astype(np.uint8),1),cv2.DIST_L2,5)[1:-1,1:-1]
    nodes=set(map(tuple,np.argwhere(sk)))
    if not nodes or len(nodes)>50_000: raise ValueError('empty or excessive skeleton')
    def neighbors(p):
        y,x=p
        result=[]
        for dy,dx in ((-1,0),(0,-1),(0,1),(1,0),(-1,-1),(-1,1),(1,-1),(1,1)):
            q=(y+dy,x+dx)
            if q in nodes and not (dy and dx and ((y+dy,x) in nodes or (y,x+dx) in nodes)):
                result.append(q)
        return sorted(result)
    graph={p:neighbors(p) for p in sorted(nodes)}
    seen=set(); chains=[]
    def edge(p,q): return tuple(sorted((p,q)))
    def walk(p,q):
        chain=[p,q]; seen.add(edge(p,q))
        while len(graph[q])==2:
            nxt=next((z for z in graph[q] if z!=p),None)
            if nxt is None or edge(q,nxt) in seen: break
            seen.add(edge(q,nxt)); chain.append(nxt); p,q=q,nxt
        return chain
    for p in graph:
        if len(graph[p])!=2:
            for q in graph[p]:
                if edge(p,q) not in seen: chains.append(walk(p,q))
    for p in graph:
        for q in graph[p]:
            if edge(p,q) not in seen: chains.append(walk(p,q))
    rows=[]
    for chain in chains:
        if len(chain)<3: continue
        for start in range(0,len(chain)-1,segment):
            part=chain[start:start+segment+1]
            if len(part)<2: continue
            arr=np.array([(x,y) for y,x in part],dtype=float)
            delta=arr[-1]-arr[0]
            if np.linalg.norm(delta)<1e-9: continue
            # Chord-perpendicular nib; estimated full local ink width from distance transform.
            angle=math.degrees(math.atan2(delta[1],delta[0]))+90
            widths=[float(dist[y,x]) for y,x in part]
            width=max(1.,min(16.,2*float(np.median(widths))-1))
            sampled=arr[::3]
            if not np.array_equal(sampled[-1],arr[-1]): sampled=np.vstack([sampled,arr[-1]])
            rows.append({'points':(sampled/[w-1,h-1]).tolist(),'width':width,'pressure':1.,'angle':angle,'duration':max(.1,len(part)/120)})
            if len(rows)>256: raise ValueError('centerline stroke budget exceeded')
    if not rows: raise ValueError('no drawable centerline')
    plan=dict(width=w,height=h,anchors={},strokes=rows)
    compile_plan(**plan)
    return plan
