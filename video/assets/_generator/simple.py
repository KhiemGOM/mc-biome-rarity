import os, sys, glob, subprocess; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from maps import *
from matplotlib.patches import Circle, Rectangle
rng=np.random.default_rng(7)
def enc(frames_fn,n,fps,out):
    p=subprocess.Popen(["ffmpeg","-y","-loglevel","error","-f","rawvideo","-pix_fmt","rgb24","-s","1920x1080","-r",str(fps),"-i","-","-c:v","libx264","-crf","18","-pix_fmt","yuv420p",out],stdin=subprocess.PIPE)
    last=None
    for k in range(n): last=frames_fn(k); p.stdin.write(last.tobytes())
    p.stdin.close(); p.wait(); print("wrote",out); return last

def clumping():
    im=page(); d=ImageDraw.Draw(im)
    d.text((960,50),"Same area, very different to find",font=F(46,True),fill=FGc,anchor="ma")
    G=(70,90,60); s=760
    for k,X in enumerate((140,1020)):
        d.rectangle([X,170,X+s,170+s],fill=G)
        if k==0:
            r=s*0.5/6/2*1.0  # 36 patches total area = 0.25*s^2 -> each patch side
            side=(0.18*s*s/36)**0.5
            for i in range(6):
                for j in range(6):
                    cx=X+s*(i+0.5)/6+rng.uniform(-25,25); cy=170+s*(j+0.5)/6+rng.uniform(-25,25)
                    d.rounded_rectangle([cx-side/2,cy-side/2,cx+side/2,cy+side/2],radius=12,fill=hexrgb(TEAL))
        else:
            side=(0.18*s*s)**0.5; cx=X+s*0.72; cy=170+s*0.3
            d.rounded_rectangle([cx-side/2,cy-side/2,cx+side/2,cy+side/2],radius=20,fill=hexrgb(ORANGE))
    d.text((140+s/2,955),"36 small patches: you bump into one fast",font=F(28),fill=FGc,anchor="ma")
    d.text((1020+s/2,955),"one big blob: easy to miss completely",font=F(28),fill=FGc,anchor="ma")
    im.save(S1+"clumping_same_area_two_panels.png")

def squiggle():
    im=page(); d=ImageDraw.Draw(im)
    d.text((960,50),"Why a straight line",font=F(46,True),fill=FGc,anchor="ma")
    for k,X in enumerate((140,1020)):
        d.rectangle([X,170,X+760,930],fill=(70,90,60)); c=(X+380,550)
        if k==0:
            pts=[c]; a=0; p=np.array(c,float)
            for _ in range(900): a+=rng.normal(0,0.35); p=p+3*np.array([np.cos(a),np.sin(a)]); p=np.clip(p,[X+10,180],[X+750,920]); pts.append(tuple(p))
            d.line(pts,fill=(255,255,255),width=4)
        else:
            d.line([c,(X+740,250)],fill=(255,255,255),width=5)
        d.ellipse([c[0]-12,c[1]-12,c[0]+12,c[1]+12],fill=(255,255,255),outline=(0,0,0),width=3)
    d.text((520,955),"wandering: keeps re-checking the same ground",font=F(28),fill=FGc,anchor="ma")
    d.text((1400,955),"straight ray: every block is new ground",font=F(28),fill=FGc,anchor="ma")
    im.save(S1+"wander_vs_straight_ray.png")

def dart_board(path, biased):
    im=page(); d=ImageDraw.Draw(im); c=(700,560)
    for r,col in [(400,(230,230,230)),(320,(200,60,60)),(240,(230,230,230)),(160,(200,60,60)),(80,(230,230,230)),(30,(200,60,60))]:
        d.ellipse([c[0]-r,c[1]-r,c[0]+r,c[1]+r],fill=col,outline=(30,30,30),width=3)
    ctr=(c[0]+210,c[1]-200) if biased else c
    for _ in range(60):
        x,y=ctr[0]+rng.normal(0,14),ctr[1]+rng.normal(0,14); d.ellipse([x-7,y-7,x+7,y+7],fill=hexrgb(TEAL),outline=(0,0,0),width=2)
    d.text((1200,380),"Precise is not" if biased else "Precise and",font=F(60,True),fill=FGc)
    d.text((1200,470),"the same as correct" if biased else "correct",font=F(60,True),fill=hexrgb(PINK) if biased else hexrgb(GREEN))
    d.text((1200,580),"Every dart lands together,\nnowhere near the bullseye.\nMore darts will not fix it." if biased else "After the fix.",font=F(30),fill=MUTc,spacing=10)
    im.save(path)

def darts_pi(secs=12,fps=30):
    N=6000; pts=rng.uniform(-1,1,(N,2)); ins=(pts**2).sum(1)<=1
    S=860; X0,Y0=110,110
    base=page(); d=ImageDraw.Draw(base)
    d.rectangle([X0,Y0,X0+S,Y0+S],outline=FGc,width=4); d.ellipse([X0,Y0,X0+S,Y0+S],outline=hexrgb(YELLOW),width=4)
    d.text((1100,110),"Throw darts at a square",font=F(46,True),fill=FGc)
    d.text((1100,180),"pi is about 4 x (darts in the circle) / (all darts)",font=F(28),fill=MUTc)
    canvas=base.copy(); cd=ImageDraw.Draw(canvas); shown=0
    def frame(k):
        nonlocal shown
        t=k/fps; m=int(N*min(1,(t/(secs-2))**2.2))
        for i in range(shown,m):
            x=X0+(pts[i,0]+1)/2*S; y=Y0+(pts[i,1]+1)/2*S; col=hexrgb(TEAL) if ins[i] else hexrgb(PINK)
            cd.ellipse([x-4,y-4,x+4,y+4],fill=col)
        shown=m; im=canvas.copy(); dd=ImageDraw.Draw(im)
        est=4*ins[:m].mean() if m else 0
        dd.text((1100,300),f"darts: {m:,}",font=F(44,True),fill=FGc)
        dd.text((1100,370),f"estimate: {est:.4f}" if m else "estimate: ?",font=F(56,True),fill=hexrgb(YELLOW))
        dd.text((1100,450),"true value: 3.1416",font=F(30),fill=MUTc)
        return im
    last=enc(frame,secs*fps,fps,S2+"darts_estimate_pi.mp4"); last.save(S2+"darts_estimate_pi_final.png")

def seed_counter(secs=4,fps=30):
    def frame(k):
        t=k/fps; v=int(215000*min(1,(t/(secs-0.8)))**3) if t<secs-0.8 else 215000
        im=page(); d=ImageDraw.Draw(im)
        d.text((960,420),f"{v:,}",font=F(180,True),fill=FGc,anchor="mm"); d.text((960,580),"real Minecraft worlds",font=F(48),fill=MUTc,anchor="mm")
        return im
    last=enc(frame,secs*fps,fps,S0+"seed_counter_0_to_215000.mp4")
    # transparent overlay version as PNG sequence is overkill; give a final frame
    last.save(S0+"seed_counter_final.png")

def caves_card():
    """A notebook scrap over the cave footage."""
    im=Image.new("RGBA",(1920,1080),(0,0,0,0))
    im.alpha_composite(nb.strip(1240,130,seed=12),(320,850)); d=ImageDraw.Draw(im)
    nb.text(d,(960,935),"Cave biomes count once you pass over them, at any depth, reachable or not","hand",38,nb.INK,"mm")
    im.save(S4C+"note_caves_count_any_depth_overlay.png")

def running():
    hits={}
    import random as _r
    files=[]
    for sd in range(1,301):
        _r.seed(sd); files.append(cached(f"demo_ray{sd}.txt","ray",sd,_r.uniform(0,2*math.pi),6000))
    pick=["river","forest","plains","beach","dripstone_caves"]
    D={b:[] for b in pick}
    for fn in files:
        h={}
        for l in open(fn):
            p=l.split()
            if p[0]=="hit": h[NAMES[int(p[1])]]=float(p[2])
        for b in pick: D[b].append(h.get(b,6000.0))
    f=fig16(); ax=f.add_axes([0.08,0.12,0.86,0.70]); style(ax)
    for b in pick:
        a=np.array(D[b]); m=np.cumsum(a)/np.arange(1,len(a)+1)
        ax.plot(np.arange(1,len(a)+1),m,color=COLS[b],lw=4,label=pretty(b))
    ax.set_xlabel("worlds walked",color=MUT,fontsize=18); ax.set_ylabel("running average walk (blocks)",color=MUT,fontsize=18)
    lg=ax.legend(fontsize=18,frameon=False); [t.set_color(FG) for t in lg.get_texts()]
    f.text(0.05,0.95,"The averages wobble, then settle",color=FG,fontsize=36,fontweight="bold",va="top")
    f.text(0.05,0.895,f"Illustration: first {len(files)} worlds of a small demo run (walks cut at 6,000 blocks). Not the certified numbers.",color=MUT,fontsize=18,va="top")
    save(f,S2+"running_average_settles_DEMO.png")

if __name__=="__main__":
    clumping(); squiggle(); dart_board(S3+"dartboard_biased.png",True); dart_board(S3+"dartboard_correct.png",False)
    caves_card(); running(); seed_counter(); darts_pi()
