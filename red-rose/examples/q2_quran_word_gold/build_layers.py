import json,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
W,H=1080,1920;SS=2;FONT='../job/fonts/Amiri-Bold.ttf'
# rows from api.alquran.cloud quran-simple 19:63-64 (split only at spaces; text not retyped)
a63=json.load(open('ayah63.json'))['data']['text'];a64=json.load(open('ayah64.json'))['data']['text']
w63=a63.split();w64=a64.split()
def j(ws): return ' '.join(ws)
# attach waqf marks to the previous word
def glue(ws):
    out=[]
    for w in ws:
        if w in ('ۖ','ۚ','ۗ','ۘ','ۙ','ۛ'): out[-1]+=w
        else: out.append(w)
    return out
w63=glue(w63);w64=glue(w64)
assert len(w63)==9 and len(w64)==18,(len(w63),len(w64))
rows=[w63[:4],w63[4:]+['﴿٦٣﴾'],w64[:5],w64[5:11],w64[11:14],w64[14:]+['﴿٦٤﴾']]
print([j(r) for r in rows])
def font(px): return ImageFont.truetype(FONT,px*SS,layout_engine=ImageFont.Layout.RAQM)
def width(t,px): l,tt,r,b=font(px).getbbox(t,direction='rtl',language='ar');return (r-l)/SS
# size: widest row = 90% width
px=100;wmax=max(width(j(r),px) for r in rows);px=int(px*0.90*W/wmax)
print('font px',px)
F=font(px)
def render(t):
    l,tt,r,b=F.getbbox(t,direction='rtl',language='ar');pad=40*SS
    im=Image.new('L',(r-l+2*pad,b-tt+2*pad),0);ImageDraw.Draw(im).text((pad-l,pad-tt),t,font=F,fill=255,direction='rtl',language='ar')
    return np.array(im),pad,l
meta=[];inks=[]
for k,r in enumerate(rows):
    t=j(r);m,pad,l=render(t);ys,xs=np.nonzero(m>127)
    m=m[ys.min()-30*SS:ys.max()+30*SS,xs.min()-30*SS:xs.max()+30*SS]
    # word column ranges (RTL): prefix widths in the same font, measured from the right ink edge
    full=F.getlength(t,direction='rtl',language='ar');edges=[]
    for i in range(len(r)+1):
        edges.append(F.getlength(j(r[:i])+(' ' if 0<i<len(r) else ''),direction='rtl',language='ar') if i else 0)
    meta.append(dict(row=k,text=t,words=r,mask=m,edges=edges,full=full))
    inks.append((ys.max()-ys.min()+1)/SS)
print('ink heights',inks)
json.dump(dict(px=px,inks=inks,rows=[j(r) for r in rows]),open('L/size.json','w'),ensure_ascii=False)
np.save('L/rows.npy',np.array([dict(text=m['text'],words=m['words'],mask=m['mask'],edges=m['edges'],full=m['full']) for m in meta],dtype=object),allow_pickle=True)
