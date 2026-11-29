import os, sys, math, subprocess, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from charts import S0,S1,S2,S3,S4B,S4C,S5
from PIL import Image, ImageDraw, ImageFont
def F(sz,b=False): return nb.font("hand",round(sz*1.2))
CACHE=os.path.join(HERE,"out","cache"); os.makedirs(CACHE,exist_ok=True)
def cached(name,*args):
    """viz output cached in out/cache (map bins, rays, spawn lists): generated once in WSL."""
    path=os.path.join(CACHE,name)
    if not os.path.exists(path):
        if name.endswith(".bin"): run(*args,path)
        else: open(path,"w").write(run(*args))
    return path
def page(): return nb.paper(margin=False)
def hexrgb(h): h=h.lstrip("#"); return tuple(int(h[i:i+2],16) for i in (0,2,4))
BGc=hexrgb(BG); FGc=hexrgb(FG); MUTc=hexrgb(MUT); YEL=hexrgb(YELLOW); ORA=hexrgb(ORANGE)
PAL=np.zeros((256,3),np.uint8)
for i,n in NAMES.items(): PAL[i]=[int(c*255) for c in COLS[n]]
def loadmap(fn):
    raw=np.fromfile(fn,dtype=np.int32); n=int(raw[0]); sx,sz,st=raw[1:4]; ids=raw[4:].reshape(n,n); return ids,int(sx),int(sz),int(st)
def mapimg(ids,size):
    return Image.fromarray(PAL[np.clip(ids,0,255)]).resize((size,size),Image.NEAREST)
def run(*a): return subprocess.run([os.path.join(VIZDIR,"viz"),*map(str,a)],capture_output=True,text=True,check=True).stdout
def parse_ray(txt):
    hits=[]
    for l in txt.splitlines():
        p=l.split()
        if p[0]=="hit": hits.append((NAMES[int(p[1])],float(p[2]),int(p[3])))
    return hits
CAVES={"deep_dark","lush_caves","dripstone_caves","sulfur_caves"}

def ray_anim(seed=101,ang=3.6513788485261798,half=10000,maxd=9000,secs=16,fps=30,out=S2+"one_world_one_ray"):
    ids,sx,sz,st=loadmap(cached(f"map{seed}_{half}.bin","map",seed,half,20))
    hits=parse_ray(open(cached(f"ray{seed}_{ang:.6f}_{maxd}.txt","ray",seed,ang,maxd)).read())
    M=1000; base=page(); mp=mapimg(ids,M); base.paste(mp,(40,40))
    d=ImageDraw.Draw(base)
    d.text((1080,50),f"One real world (seed {seed}), one ray",font=F(40,True),fill=FGc)
    d.text((1080,105),"Each biome is written down the first time the ray touches it, at any depth.",font=F(22),fill=MUTc)
    sc=M/(2*half); cx=40+M/2; cy=40+M/2
    def P(dist): return (cx+dist*math.cos(ang)*sc, cy+dist*math.sin(ang)*sc)
    import tempfile, os
    tmp=tempfile.mkdtemp(); n=int(secs*fps)
    proc=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","1920x1080","-r",str(fps),"-i","-","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out+".mp4"],stdin=subprocess.PIPE)
    last=None
    for k in range(n):
        t=k/fps; prog=min(1,max(0,(t-1)/(secs-3))); r=maxd*prog**1.6
        im=base.copy(); dd=ImageDraw.Draw(im)
        x1,y1=P(r); dd.line([(cx,cy),(x1,y1)],fill=(0,0,0),width=9); dd.line([(cx,cy),(x1,y1)],fill=(255,255,255),width=5)
        dd.ellipse([cx-11,cy-11,cx+11,cy+11],fill=(255,255,255),outline=(0,0,0),width=3)
        shown=[h for h in hits if h[1]<=r]
        for i,(b,dist,y) in enumerate(shown):
            px,py=P(dist); dd.ellipse([px-8,py-8,px+8,py+8],fill=tuple(PAL[INV[b]]),outline=(255,255,255),width=2)
            col=0 if i<13 else 1; row=i%13
            X=1080+col*420; Y=180+row*60
            dd.rectangle([X,Y,X+34,Y+34],fill=tuple(PAL[INV[b]]),outline=(255,255,255),width=2)
            dd.text((X+48,Y+2),pretty(b)+(" (cave)" if b in CAVES else ""),font=F(22),fill=FGc)
            dd.text((X+400,Y+2),f"{dist:,.0f}",font=F(22,True),fill=ORA,anchor="ra")
        dd.text((1080,990),f"walked: {r:,.0f} blocks",font=F(34,True),fill=YEL)
        proc.stdin.write(im.tobytes()); last=im
    proc.stdin.close(); proc.wait(); last.save(out+"_final.png"); print("wrote",out)

def tiled(n_x=8,n_y=4,half=4000,step=64):
    W=1920; cell=200; pad=24; im=page(); d=ImageDraw.Draw(im)
    d.text((60,40),"Then do it again. And again. 215,000 times.",font=F(44,True),fill=FGc)
    d.text((60,105),"32 real Minecraft 26.3 worlds, one random ray from each spawn",font=F(24),fill=MUTc)
    x0=(1920-(n_x*cell+(n_x-1)*pad))//2; y0=180
    for j in range(n_y):
        for i in range(n_x):
            s=2000+j*n_x+i; ids,sx,sz,st=loadmap(cached(f"map{s}_{half}_{step}.bin","map",s,half,step))
            m=mapimg(ids,cell); X=x0+i*(cell+pad); Y=y0+j*(cell+pad); im.paste(m,(X,Y))
            import random; random.seed(s); a=random.uniform(0,2*math.pi)
            c=(X+cell/2,Y+cell/2); e=(c[0]+math.cos(a)*cell*0.6,c[1]+math.sin(a)*cell*0.6)
            d.line([c,e],fill=(0,0,0),width=5); d.line([c,e],fill=(255,255,255),width=3)
            d.ellipse([c[0]-5,c[1]-5,c[0]+5,c[1]+5],fill=(255,255,255),outline=(0,0,0))
            # crop to cell: overdraw borders
    # mask overflow from rays outside the cells: redraw gaps (rays clipped visually by redrawing background strips)
    im2=page(); d2=ImageDraw.Draw(im2); d2.text((60,40),"Then do it again. And again. 215,000 times.",font=F(44,True),fill=FGc); d2.text((60,105),"32 real Minecraft 26.3 worlds, one random ray from each spawn",font=F(24),fill=MUTc)
    for j in range(n_y):
        for i in range(n_x):
            X=x0+i*(cell+pad); Y=y0+j*(cell+pad); im2.paste(im.crop((X,Y,X+cell,Y+cell)),(X,Y))
    im2.save(S2+"many_worlds_grid.png"); print("wrote grid")

def band(seed=101,ang=3.6513788485261798,half=3000,step=8):
    ids,sx,sz,st=loadmap(cached(f"map{seed}_{half}_{step}.bin","map",seed,half,step))
    for rad,lab,fn in [(128,"8 chunks (128 blocks)","sight_band_8_chunks.png"),(512,"32 chunks (512 blocks)","sight_band_32_chunks.png")]:
        M=1000; im=page(); im.paste(mapimg(ids,M),(40,40))
        ov=Image.new("RGBA",(1920,1080),(0,0,0,0)); od=ImageDraw.Draw(ov)
        sc=M/(2*half); cx=cy=40+M/2; L=half*1.5
        ex,ey=cx+math.cos(ang)*L*sc,cy+math.sin(ang)*L*sc
        od.line([(cx,cy),(ex,ey)],fill=(255,240,150,110),width=int(2*rad*sc)); od.ellipse([cx-rad*sc,cy-rad*sc,cx+rad*sc,cy+rad*sc],fill=(255,240,150,110))
        clip=Image.new("L",ov.size,0); ImageDraw.Draw(clip).rectangle([40,40,40+M-1,40+M-1],fill=255)
        ov.putalpha(Image.composite(ov.getchannel("A"),clip,clip))
        im=Image.alpha_composite(im.convert("RGBA"),ov).convert("RGB"); d=ImageDraw.Draw(im)
        mline=Image.new("RGBA",im.size,(0,0,0,0)); md=ImageDraw.Draw(mline)
        md.line([(cx,cy),(ex,ey)],fill=(0,0,0,255),width=7); md.line([(cx,cy),(ex,ey)],fill=(255,255,255,255),width=3)
        mline.putalpha(Image.composite(mline.getchannel("A"),clip,clip)); im=Image.alpha_composite(im.convert("RGBA"),mline).convert("RGB"); d=ImageDraw.Draw(im)
        im.paste(page().crop((1040,0,1920,1080)),(1040,0)); d=ImageDraw.Draw(im)
        d.text((1080,60),"Now open your eyes",font=F(48,True),fill=FGc)
        d.text((1080,140),f"A biome counts once it is within {lab}",font=F(28),fill=YEL)
        d.text((1080,200),f"of the path. Seed {seed}, 6 km wide view.",font=F(24),fill=MUTc)
        im.save(S4B+fn); print("wrote",fn)

def spawn_heat():
    xy=np.loadtxt(cached("spawns_1_20000.txt","spawns",1,20000))[:,1:]
    f=fig16()
    for k,(pts,ttl) in enumerate([(xy,"Where 20,000 spawns land"),(np.random.default_rng(1).uniform(-1024,1024,(20000,2)),"20,000 random points")]):
        ax=f.add_axes([0.06+k*0.48,0.08,0.40,0.74]); style(ax)
        if k==0:
            h=ax.hexbin(pts[:,0],pts[:,1],gridsize=60,extent=(-1024,1024,-1024,1024),bins="log",cmap="magma",mincnt=1)
        else:
            ax.scatter(pts[:,0],pts[:,1],s=1,color=TEAL,alpha=0.5)
        ax.set_xlim(-1024,1024); ax.set_ylim(-1024,1024); ax.set_aspect("equal"); ax.set_title(ttl,color=FG,fontsize=26,fontweight="bold",loc="left")
        ax.set_xlabel("x (blocks)",color=MUT,fontsize=16); ax.set_ylabel("z (blocks)",color=MUT,fontsize=16)
    z=(np.abs(xy).sum(1)==0).mean()*100; w=(np.hypot(xy[:,0],xy[:,1])<=256).mean()*100
    f.text(0.06,0.95,"Your spawn is not a random spot",color=FG,fontsize=36,fontweight="bold",va="top")
    f.text(0.06,0.895,f"Minecraft 26.3, seeds 1 to 20,000. {z:.0f}% spawn exactly at 0, 0 and {w:.0f}% within 256 blocks of it. Colour = log count.",color=MUT,fontsize=18,va="top")
    save(f,S1+"spawn_heatmap_vs_random.png")

if __name__=="__main__":
    what=sys.argv[1:]
    if "heat" in what: spawn_heat()
    if "band" in what: band()
    if "grid" in what: tiled()
    if "ray" in what: ray_anim()
