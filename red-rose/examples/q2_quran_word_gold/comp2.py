import json,subprocess,sys,numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
W,H,FPS,SS=1080,1920,60,2
R=np.load('L/rows.npy',allow_pickle=True)
WHITE=np.array([250,251,254],np.float32)/255;GOLD=np.array([73,199,242],np.float32)/255  # BGR of [242,199,73]
# word start times (faster-whisper on the source recitation), per row
T=[[0.00,0.68,2.18,2.68],[3.76,4.10,5.30,5.80,6.76,7.30],[8.18,9.32,10.56,11.28,12.08],
   [12.98,13.52,14.20,14.82,16.08,16.74],[17.72,18.58,19.22],[20.18,21.16,21.72,22.62,23.20]]
WIN=[(0.0,3.62),(3.62,8.08),(8.08,12.88),(12.88,17.62),(17.62,99),(17.62,99)]
YC=1345
def down(m): return cv2.resize(m.astype(np.float32),(m.shape[1]//SS,m.shape[0]//SS),interpolation=cv2.INTER_AREA)
rows=[]
for k,r in enumerate(R):
    m=r['mask'].astype(np.float32)/255;fill=down(m)
    h,w=fill.shape;ys,xs=np.nonzero(fill>0.5);inkh=ys.max()-ys.min()+1
    T_=max(5,round(0.05*inkh))
    d=cv2.distanceTransform((fill<0.5).astype(np.uint8),cv2.DIST_L2,5);outl=np.clip(T_+0.5-d,0,1)
    plate=cv2.GaussianBlur(cv2.dilate((fill>0.3).astype(np.float32),np.ones((25,25))),(0,0),10)*0.45
    # word column masks: edges are pen advances from the right edge of the text run
    xr=xs.max()+1;scale=(xs.max()-xs.min()+1)/(r['full']/SS)
    words=[]
    for i in range(len(r['words'])):
        a=xr-r['edges'][i+1]/SS*scale;b=xr-r['edges'][i]/SS*scale
        if i==len(r['words'])-1: a=0
        if i==0: b=w
        words.append([a,b])
    # snap every inner boundary to the centre of the nearest blank-column run (marks stay with their word)
    blank=(fill>0.15).sum(0)==0
    def snap(x):
        best=None
        for d in range(0,40):
            for xx in (int(x)-d,int(x)+d):
                if 0<=xx<w and blank[xx]:
                    l=xx;rr=xx
                    while l>0 and blank[l-1]: l-=1
                    while rr<w-1 and blank[rr+1]: rr+=1
                    return (l+rr)/2
        return x
    for i in range(len(words)-1):
        c=snap(words[i][0]);words[i][0]=c;words[i+1][1]=c
    words=[(lambda a,b:(lambda cm:(cm.__setitem__(slice(int(max(0,a)),int(min(w,b))),1),cm[None,:])[1])(np.zeros(w,np.float32)))(a,b) for a,b in words]
    rows.append(dict(fill=fill,outl=outl,plate=plate,words=words,inkh=inkh,y0=ys.min(),y1=ys.max(),x0=xs.min(),x1=xs.max(),w=w,h=h))
# placement (top-left of each row canvas)
def place(k,cy):
    r=rows[k];return int(540-(r['x0']+r['x1'])/2),int(cy-(r['y0']+r['y1'])/2)
P={k:place(k,YC) for k in range(4)}
r4,r5=rows[4],rows[5];gap=14
P[4]=(int(540-(r4['x0']+r4['x1'])/2),int(YC-gap/2-r4['y1']));P[5]=(int(540-(r5['x0']+r5['x1'])/2),int(YC+gap/2-r5['y0']))
blk_bottom=max(P[k][1]+rows[k]['y1'] for k in range(6))
def lay(name):
    a=cv2.imread(name,cv2.IMREAD_UNCHANGED).astype(np.float32)/255;return a[...,:3],a[...,3:]
HDR=lay('../hdr_new.png')
# small elements: sura label + handle, rendered here (Amiri Bold, gold / white with outline)
def small(text,px,col,y,name,dr='rtl'):
    f=ImageFont.truetype('../job/fonts/Amiri-Bold.ttf',px*SS,layout_engine=ImageFont.Layout.RAQM)
    l,t,rr,b=f.getbbox(text,direction=dr)
    im=Image.new('L',(rr-l+80,b-t+80));ImageDraw.Draw(im).text((40-l,40-t),text,font=f,fill=255,direction=dr)
    m=down(np.array(im)/255.);d=cv2.distanceTransform((m<0.5).astype(np.uint8),cv2.DIST_L2,5);o=np.clip(4.5-d,0,1)
    sh=cv2.GaussianBlur(np.maximum(m,o),(0,0),5)*0.55
    hh,ww=m.shape;c=np.zeros((H,W,3),np.float32);al=np.zeros((H,W,1),np.float32)
    x=540-ww//2;yy=int(y-hh/2)
    ink=np.zeros((hh,ww,3),np.float32);ink[:]=col
    tot=np.clip(sh+o+m,0,1);cc=(ink*m[...,None]+0.03*(1-m[...,None]))  # dark outline/shadow, coloured fill
    c[yy:yy+hh,x:x+ww]=cc;al[yy:yy+hh,x:x+ww,0]=np.maximum(np.maximum(sh,o),m)
    ys,xs=np.nonzero(m>0.5);return (c,al),(yy+ys.min(),yy+ys.max())
SURA,sb=small('﴿ سورة مريم ﴾',44,GOLD,blk_bottom+70,'sura')
HND,hb=small('@elkosif',38,WHITE*0.97,sb[1]+58,'handle','ltr')
json.dump(dict(P={k:list(v) for k,v in P.items()},blk_bottom=int(blk_bottom),sura_ink=[int(v) for v in sb],handle_ink=[int(v) for v in hb],
  inkh=[int(r['inkh']) for r in rows]),open('L/layout.json','w'))
def ease(x): x=min(1,max(0,x));return x*x*(3-2*x)
def put(out,c,al,a=1.0): out[:]=out*(1-al*a)+c*al*a
def put_row(out,k,t,alpha,sc):
    r=rows[k];x,y=P[k];h,w=r['h'],r['w']
    reg=out[y:y+h,x:x+w]
    gold=np.zeros((h,w),np.float32)
    for i,cm in enumerate(r['words']):
        g=ease((t-T[k][i])/0.2) if t>=T[k][i] else 0
        if g>0: gold=np.maximum(gold,cm*g)
    fill=r['fill'][...,None];col=WHITE*(1-gold[...,None])+GOLD*gold[...,None]
    pl,ol=r['plate'][...,None],r['outl'][...,None]
    layers=[(np.full((h,w,3),0.02,np.float32),pl),(np.full((h,w,3),0.03,np.float32),ol),(col,fill)]
    if sc<0.999:
        M=cv2.getRotationMatrix2D((w/2,h/2),0,sc);layers=[(cv2.warpAffine(c,M,(w,h)),cv2.warpAffine(a,M,(w,h))[...,None]) for c,a in layers]
    for c,a in layers: put(reg,c,a,alpha)
def frame(out,t):
    put(out,*HDR);put(out,*SURA);put(out,*HND)
    for k,(a,e) in enumerate(WIN):
        if a<=t<e:
            x=min(1,(t-a)/0.25,(e-t)/0.2) if e<90 else min(1,(t-a)/0.25)
            if a==0: x=min(1,(t+0.12)/0.25,(e-t)/0.2)
            put_row(out,k,t,ease(x),0.94+0.06*ease(x))
if __name__=='__main__':
    test=[int(v) for v in sys.argv[1].split(',')] if len(sys.argv)>1 else None
    dec=subprocess.Popen(['ffmpeg','-v','error','-i','../x/reel.mp4','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    enc=None if test else subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i','../x/reel.mp4',
      '-map','0:v','-map','1:a','-c:v','libx264','-preset','slow','-crf','16','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart','reel.mp4'],stdin=subprocess.PIPE)
    n=0
    while True:
        b=dec.stdout.read(W*H*3)
        if len(b)<W*H*3: break
        if test is None or n in test:
            out=np.frombuffer(b,np.uint8).reshape(H,W,3).astype(np.float32)/255;frame(out,n/FPS)
            o=(np.clip(out,0,1)*255+.5).astype(np.uint8)
            if test is None: enc.stdin.write(o.tobytes())
            else: cv2.imwrite(f'L/t{n}.jpg',o)
        n+=1
        if test and n>max(test): dec.kill();break
    if enc: enc.stdin.close();enc.wait()
    print('frames',n)
