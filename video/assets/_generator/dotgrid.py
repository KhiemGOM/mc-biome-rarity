import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maps import *
ids,cx,cz,st=loadmap(cached("pg_2002_3411_-828.bin","mapc",2002,3411,-828,256,4)); n=ids.shape[0]; half=256; PG=INV["pale_garden"]
def biome_at(x,z):  # x,z relative block coords in window [-256,256)
    i=int((x+half)//4); j=int((z+half)//4)
    if 0<=i<n and 0<=j<n: return ids[j,i]
    return -1
rng=np.random.default_rng(3); best=None
for _ in range(20000):
    a=rng.uniform(0,np.pi); off=rng.uniform(-60,60); ph=rng.uniform(0,16)
    nx,nz=-np.sin(a),np.cos(a); d=np.array([np.cos(a),np.sin(a)])
    ts=np.arange(-250,250,1.0)
    pts=[(off*nx+t*d[0], off*nz+t*d[1]) for t in ts]
    hit1=[biome_at(*p)==PG for p in pts]
    if sum(hit1)<20: continue
    t16=np.arange(-250+ph,250,16.0)
    hit16=any(biome_at(off*nx+t*d[0],off*nz+t*d[1])==PG for t in t16)
    if not hit16:
        L=sum(hit1)
        if best is None or L>best[0]: best=(L,a,off,ph)
print(best)
L,a,off,ph=best; nx,nz=-np.sin(a),np.cos(a); d=(np.cos(a),np.sin(a))
M=1000; sc=M/(2*half)
for stage in ("grid","reveal"):
    im=page(); im.paste(mapimg(ids,M),(40,40)); dr=ImageDraw.Draw(im)
    P=lambda x,z:(40+(x+half)*sc,40+(z+half)*sc)
    p0=P(off*nx-260*d[0],off*nz-260*d[1]); p1=P(off*nx+260*d[0],off*nz+260*d[1])
    dr.line([p0,p1],fill=(0,0,0),width=6); dr.line([p0,p1],fill=(255,255,255),width=2)
    for t in np.arange(-250+ph,250,16.0):
        x,z=off*nx+t*d[0],off*nz+t*d[1]; px,py=P(x,z)
        dr.ellipse([px-9,py-9,px+9,py+9],fill=(255,255,255),outline=(0,0,0),width=3)
    if stage=="reveal":
        for t in np.arange(-250,250,1.0):
            x,z=off*nx+t*d[0],off*nz+t*d[1]
            if biome_at(x,z)==PG:
                px,py=P(x,z); dr.ellipse([px-5,py-5,px+5,py+5],fill=hexrgb(PINK))
    dr.text((1080,60),"Checking every 16 blocks",font=F(48,True),fill=FGc)
    dr.text((1080,140),"White dots: where my first version looked.",font=F(26),fill=FGc)
    if stage=="reveal":
        dr.text((1080,200),f"Pink: {L} blocks of pale garden on this path.",font=F(26),fill=hexrgb(PINK))
        dr.text((1080,245),"Not one dot lands on it.",font=F(26),fill=hexrgb(PINK))
    dr.text((1080,990),f"Real pale garden patch, seed 2002, around x {cx}, z {cz}. View is 512 blocks wide.",font=F(20),fill=MUTc)
    im.save(S3+f"dot_grid_pale_garden_{stage}.png")
print("ok")
