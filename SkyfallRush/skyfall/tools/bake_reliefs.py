import numpy as np, json, sys
from PIL import Image
from scipy import ndimage
from scipy.spatial import Delaunay
from skimage import measure
K=3.4/256
D='skyfall/assets/characters/'
def clean(id):
    im=Image.open(D+id+'.png').convert('RGBA'); a=np.array(im)
    if id=='ship_5':
        mx=a[:,:,:3].max(2).astype(float); mn=a[:,:,:3].min(2).astype(float)
        sat=(mx-mn)/(mx+1)
        bad=(mx<125)&(sat<0.45)
        a[bad,3]=0
    Image.fromarray(a).save(D+id+'.png')
def bake(id,hmax=16.0):
    im=Image.open(D+id+'.png').convert('RGBA'); a=np.array(im)
    mask=a[:,:,3]>60
    lab,n=ndimage.label(mask); sizes=ndimage.sum(mask,lab,range(1,n+1))
    mask=np.isin(lab,[i+1 for i,s in enumerate(sizes) if s>150])
    dt=ndimage.distance_transform_edt(mask)
    sm=ndimage.gaussian_filter(mask.astype(float),1.0)
    pts=[]
    for c in measure.find_contours(np.pad(sm,1),0.5):
        c=c-1
        if len(c)<12: continue
        d=np.r_[0,np.cumsum(np.hypot(*np.diff(c,axis=0).T))]; L=d[-1]
        m=max(int(L/2.5),8); s=np.linspace(0,L,m,endpoint=False)
        rr=np.interp(s,d,c[:,0]); cc=np.interp(s,d,c[:,1])
        pts+=list(zip(cc,rr))
    nb=len(pts); sp=6.0; row=0
    yy=0.0
    while yy<256:
        xx=(sp/2 if row%2 else 0.0)
        while xx<256:
            if dt[int(min(yy,255)),int(min(xx,255))]>=4.0: pts.append((xx,yy))
            xx+=sp
        yy+=sp*0.866; row+=1
    P=np.clip(np.array(pts),0,255.0)
    tri=Delaunay(P)
    maskd=ndimage.binary_dilation(mask,iterations=2)
    def inm(p): return maskd[int(min(max(p[1],0),255)),int(min(max(p[0],0),255))]
    keep=[]
    for s in tri.simplices:
        p=P[s]
        if not inm(p.mean(0)): continue
        if max(np.linalg.norm(p[0]-p[1]),np.linalg.norm(p[1]-p[2]),np.linalg.norm(p[2]-p[0]))>26: continue
        if not (inm((p[0]+p[1])/2) and inm((p[1]+p[2])/2) and inm((p[2]+p[0])/2)): continue
        keep.append(s)
    keep=np.array(keep)
    dtv=ndimage.map_coordinates(dt,[P[:,1],P[:,0]],order=1)
    h=hmax*(dtv/dt.max())**0.65
    h[:nb]=0.0
    N=len(P)
    shift=0.0
    if id=='bat_1':
        rgb0=a[:,:,:3]; w0=(rgb0.min(2)>175)&mask; shift=(np.nonzero(w0)[1].mean()-128)*K
    X=(P[:,0]-128)*K-shift; Z=(P[:,1]-128)*K; Y=h*K
    V=np.vstack([np.c_[X,Y,Z],np.c_[X,-Y,Z]])
    UV=np.vstack([P/256.0,P/256.0])
    I=np.vstack([keep,keep[:,[0,2,1]]+N])
    ys,xs=np.nonzero(mask)
    top=ys.min(); nose_x=xs[ys<=top+2].mean()
    ty,tx=np.unravel_index(np.argmax(dt),dt.shape)
    meta={"nose":[(nose_x-128)*K-shift,(top-128)*K],"tail_z":(ys.max()-128)*K,"thick":[(tx-128)*K,(ty-128)*K,float(dt.max())*K],
          "halfw":(xs.max()-xs.min())*K/2}
    if id=='bat_1':
        rgb=a[:,:,:3]; white=(rgb.min(2)>175)&mask
        wy,wx=np.nonzero(white)
        meta["eye"]=[(wx.mean()-128)*K-shift,(wy.mean()-128)*K,float(np.sqrt(len(wx)/np.pi))*K]
    json.dump({"v":[round(float(x),4) for x in V.ravel()],"uv":[round(float(x),4) for x in UV.ravel()],"i":[int(x) for x in I.ravel()],"meta":meta},open(f'skyfall/assets/models/{id}.json','w'))
    print(id,len(P),len(I),meta)
if __name__=='__main__':
    if 'rotbat' in sys.argv:
        im=Image.open(D+'bat_1.png'); im.rotate(180).save(D+'bat_1.png')
    ids=['lumen_bird','shadow_raven','ship_1','ship_2','ship_3','ship_4','ship_5','ship_6','ship_7','ship_9','bat_1']
    for i in ids:
        clean(i); bake(i, 12.0 if i in('lumen_bird','shadow_raven','bat_1') else 16.0)
