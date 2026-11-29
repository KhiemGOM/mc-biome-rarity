import os, sys; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
from PIL import Image
from matplotlib.patches import Rectangle, FancyBboxPatch
import matplotlib.patheffects as pe
S0=OUT+"00_cold_open/"; S1=OUT+"01_what_is_rare/"; S2=OUT+"02_monte_carlo/"; S3=OUT+"03_how_do_i_know/"
S4=OUT+"04_countdown/"; S4B=OUT+"04b_open_your_eyes/"; S4C=OUT+"04c_reading_the_ranking/"; S5=OUT+"05_outro/"

# ---------- spawn ratio tables
def rho_tables():
    t0={}; tx={}; sec=0
    for l in open(res("mc263_r0_spawnratio.md")):
        if l.startswith("## How far"): sec=1
        if not re.match(r"\| [a-z]",l) or l.startswith("| biome"): continue
        c=[x.strip() for x in l.strip().strip("|").split("|")]
        if sec==0: lo,hi=[float(v) for v in re.findall(r"[\d.]+",c[4])]; t0[c[0]]=(float(c[3]),lo,hi)
        else:
            vals=[]
            for cell in c[1:]:
                v=[float(x) for x in re.findall(r"[\d.]+",cell)]; vals.append(v)
            tx[c[0]]=vals
    return t0,tx
T0,TX=rho_tables(); XS=[0,128,512,2048,8192,32768]

def ranking_chart(r, top, path, title, sub, h=10.8):
    rows=sorted(EPS[r].items(), key=lambda kv:-kv[1][0])[:top]
    f=plt.figure(figsize=(19.2,h),dpi=100,facecolor=BG)
    ax=f.add_axes([0.25,0.06,0.70,0.80*10.8/h if h>10.8 else 0.80]); style(ax)
    if h>10.8: ax.set_position([0.25,0.03,0.70,0.93])
    n=len(rows); xmax=max(e+p for _,(e,p) in rows)*1.16
    for i,(b,(e,p)) in enumerate(rows):
        y=n-1-i
        ax.barh(y,e,height=0.72,color=COLS[b],edgecolor=FG,lw=1.5)
        ax.add_patch(Rectangle((e-p,y-0.36),2*p,0.72,facecolor="white",alpha=0.55,lw=0))
        ax.plot([e-p,e+p],[y,y],color="black",lw=2.2); ax.plot([e-p,e-p],[y-.25,y+.25],color="black",lw=2.2); ax.plot([e+p,e+p],[y-.25,y+.25],color="black",lw=2.2)
        ax.text(e+p+xmax*0.01,y,f"{e:,.0f} ± {p:,.0f}",va="center",color=FG,fontsize=19 if n>25 else 18)
        a,z,_=ORD[r][b]; lab=f"#{a}" if a==z else f"{a}-{z}"
        ax.text(-xmax*0.30,y,lab,va="center",ha="left",color=YELLOW if a!=z else FG,fontsize=19 if n>25 else 19,fontweight="bold")
    ax.set_yticks(range(n)); ax.set_yticklabels([pretty(b) for b,_ in rows][::-1],fontsize=19 if n>25 else 19,color=FG)
    # tie brackets
    i=0
    while i<n:
        a,z,_=ORD[r][rows[i][0]]
        if a!=z:
            j=i
            while j+1<n and ORD[r][rows[j+1][0]][0]<=z: z=max(z,ORD[r][rows[j+1][0]][1]); j+=1
            y1,y0=n-1-i,n-1-j
            x=-xmax*0.315
            ax.plot([x,x],[y0-.3,y1+.3],color=YELLOW,lw=3,clip_on=False)
            for yy in (y0-.3,y1+.3): ax.plot([x,x+xmax*0.008],[yy,yy],color=YELLOW,lw=3,clip_on=False)
            i=j+1
        else: i+=1
    ax.set_xlim(0,xmax); ax.set_ylim(-0.7,n-0.3)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,_: f"{v:,.0f}"))
    ax.set_xlabel("average walk from spawn (blocks)",color=MUT,fontsize=21)
    f.text(0.05,0.955 if h<=10.8 else 0.985,title,color=FG,fontsize=42,fontweight="bold",va="top")
    f.text(0.05,0.905 if h<=10.8 else 0.975,sub,color=MUT,fontsize=21,va="top")
    save(f,path)

def lower_third(rank,b):
    """A torn notebook scrap over the footage: circled rank, biome in ink, the walk underneath (transparent PNG)."""
    from PIL import Image, ImageDraw
    e,p=EPS[0][b]; hrs=hours(e); h=int(hrs); m=int(round((hrs-h)*60))
    im=Image.new("RGBA",(1920,1080),(0,0,0,0))
    sh=Image.new("RGBA",(1920,1080),(0,0,0,0)); ImageDraw.Draw(sh).rectangle([92,792,1092,1032],fill=(0,0,0,120))
    from PIL import ImageFilter
    im=Image.alpha_composite(im,sh.filter(ImageFilter.GaussianBlur(12)))
    st=nb.strip(1000,230,seed=rank).rotate(-1.2,expand=True,resample=Image.BICUBIC)
    im.alpha_composite(st,(60,760))
    d=ImageDraw.Draw(im)
    nb.text(d,(250,895),f"#{rank}","hand",110,nb.RED,"mm")
    nb.circle(d,(170,825,330,965),nb.RED,5,seed=rank)
    nb.text(d,(380,815),pretty(b),"hand",72,nb.INK)
    nb.text(d,(384,905),f"{e:,.0f} ± {p:,.0f} blocks from spawn","hand",36,nb.INK)
    nb.text(d,(384,955),f"about {h} h {m:02d} min of non-stop sprinting","note",32,nb.PENCIL)
    path=S4+("SPOILER_" if rank==1 else "")+f"lowerthird_rank{rank}_{b}.png"; im.save(path); print("wrote",path)

def spawn_bars():
    pick=["desert","savanna","plains","forest","taiga","jungle","snowy_plains","dark_forest","deep_dark","dripstone_caves","lush_caves","beach","stony_shore","ocean","deep_ocean","cold_ocean","river","frozen_river"]
    f=fig16(); ax=f.add_axes([0.22,0.10,0.72,0.74]); style(ax)
    n=len(pick)
    for i,b in enumerate(pick):
        y=n-1-i; v,lo,hi=T0[b]
        ax.barh(y,max(v,0.012),color=COLS[b],edgecolor=FG,lw=1.5,height=0.7)
        ax.plot([lo,min(hi,3.2)],[y,y],color=FG,lw=2.5)
        ax.text(min(hi,3.2)+0.03 if v>0.004 else 0.06,y+0.0,f"{v:.2f}x" if v>0.004 else "never", va="center",color=FG,fontsize=21,fontweight="bold",
                path_effects=[pe.withStroke(linewidth=3,foreground=BG)])
    ax.axvline(1,color=YELLOW,lw=2.5,ls="--"); ax.text(1.02,n-0.2,"same as a random spot",color=YELLOW,fontsize=20)
    ax.set_yticks(range(n)); ax.set_yticklabels([pretty(b) for b in pick][::-1],fontsize=22,color=FG)
    ax.set_xlim(0,2.6); ax.set_xlabel("how much more likely your spawn point is to be in this biome than a random spot (area divided out)",color=MUT,fontsize=20)
    f.text(0.05,0.95,"Where the game puts your spawn",color=FG,fontsize=45,fontweight="bold",va="top")
    f.text(0.05,0.895,"Minecraft 26.3, 215,000 spawns. Thin line = proven range. Oceans and rivers: 0 in 215,000.",color=MUT,fontsize=22,va="top")
    save(f,S1+"spawn_effect_bars.png")

def spawn_curves(pick,path,title):
    f=fig16(); ax=f.add_axes([0.08,0.12,0.86,0.70]); style(ax)
    xp=[64]+XS[1:]  # draw x=0 at 64 on a log axis
    for b in pick:
        v=TX[b]; mid=[max(t[0],0.005) for t in v]; lo=[max(t[1],0.005) for t in v]; hi=[min(t[2],4) for t in v]
        ax.fill_between(xp,lo,hi,color=COLS[b],alpha=0.18,lw=0)
        ax.plot(xp,mid,"-o",color=COLS[b],lw=4,ms=9,mec=FG,label=pretty(b))
    ax.set_xscale("log"); ax.set_xticks(xp); ax.set_xticklabels(["at spawn","128","512","2,048","8,192","32,768"],fontsize=21)
    ax.axhline(1,color=YELLOW,lw=2,ls="--"); ax.set_ylim(0,2.3); ax.set_xlabel("blocks walked from spawn",color=MUT,fontsize=22)
    ax.set_ylabel("spawn effect (1 = no effect)",color=MUT,fontsize=22)
    ax.axvspan(2048,40000,color=GREEN,alpha=0.06); ax.text(2300,2.15,"gone by about 2,000 blocks",color=GREEN,fontsize=22)
    lg=ax.legend(fontsize=21,frameon=False,loc="upper right",bbox_to_anchor=(1,0.93)); [t.set_color(FG) for t in lg.get_texts()]
    f.text(0.05,0.95,title,color=FG,fontsize=45,fontweight="bold",va="top")
    save(f,path)

def mushroom_payoff():
    b="mushroom_fields"; v=TX[b]
    f=fig16(); ax=f.add_axes([0.08,0.12,0.86,0.70]); style(ax); xp=[64]+XS[1:]
    ax.fill_between(xp,[t[1] for t in v],[min(t[2],2) for t in v],color=COLS[b],alpha=0.2,lw=0)
    ax.plot(xp,[t[0] for t in v],"-o",color=COLS[b],lw=5,ms=11,mec=FG)
    ax.set_xscale("log"); ax.set_xticks(xp); ax.set_xticklabels(["at spawn","128","512","2,048","8,192","32,768"],fontsize=21)
    ax.axhline(1,color=YELLOW,lw=2,ls="--"); ax.set_ylim(0,1.3)
    ax.annotate("never at spawn\n(0 in 215,000)",(64,0.0),(90,0.55),color=FG,fontsize=25,arrowprops=dict(arrowstyle="->",color=FG))
    ax.annotate("about 0.14x within 512 blocks",(512,0.14),(700,0.35),color=FG,fontsize=25,arrowprops=dict(arrowstyle="->",color=FG))
    ax.set_xlabel("blocks walked from spawn",color=MUT,fontsize=22); ax.set_ylabel("spawn effect (1 = no effect)",color=MUT,fontsize=22)
    f.text(0.05,0.95,"Mushroom fields: pushed away from spawn",color=FG,fontsize=45,fontweight="bold",va="top")
    f.text(0.05,0.895,"The push is gone after about 2,000 blocks. The walk to find one is about 150,000.",color=MUT,fontsize=24,va="top")
    save(f,S4+"SPOILER_mushroom_spawn_push.png")

def radius_bars():
    f=fig16(); top=10
    for k,(r,lab) in enumerate([(0,"Step on it"),(128,"8 chunks"),(512,"32 chunks")]):
        rows=sorted(EPS[r].items(), key=lambda kv:-kv[1][0])[:top]
        ax=f.add_axes([0.075+k*0.33,0.07,0.17,0.76]); style(ax)
        n=len(rows); xm=max(e+p for _,(e,p) in rows)*1.05
        for i,(b,(e,p)) in enumerate(rows):
            y=n-1-i; ax.barh(y,e,color=COLS[b],edgecolor="white",lw=1,height=0.7)
            ax.plot([e-p,e+p],[y,y],color="black",lw=2)
            a,z,_=ORD[r][b]; ax.text(xm*1.02,y,f"#{a}" if a==z else f"{a}-{z}",va="center",fontsize=18,color=YELLOW if a!=z else FG,fontweight="bold")
        ax.set_yticks(range(n)); ax.set_yticklabels([pretty(b) for b,_ in rows][::-1],fontsize=13,color=FG)
        ax.set_xlim(0,xm); ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v,_: f"{v/1000:.0f}k"))
        ax.set_title(lab,color=FG,fontsize=30,fontweight="bold",loc="left")
    f.text(0.03,0.97,"The top 10 at three sight distances",color=FG,fontsize=42,fontweight="bold",va="top")
    f.text(0.03,0.925,"Average walk from spawn in blocks. Yellow ranks are ties the maths cannot separate. 26.3.",color=MUT,fontsize=21,va="top")
    save(f,S4B+"SPOILER_three_radius_bars.png")

def slope():
    rs=[0,128,512]
    pos={r:{b:i+1 for i,(b,_) in enumerate(sorted(EPS[r].items(),key=lambda kv:-kv[1][0]))} for r in rs}
    sel=[b for b,_ in sorted(EPS[0].items(),key=lambda kv:-kv[1][0])[:11]]+["badlands"]
    f=fig16(); ax=f.add_axes([0.2,0.03,0.6,0.78]); ax.axis("off")
    ax.set_xlim(-0.05,2.05); ymax=max(pos[r][b] for r in rs for b in sel); ax.set_ylim(ymax+0.7,0.3)
    hl=("mushroom_fields","eroded_badlands","pale_garden")
    for b in sel:
        ys=[pos[r][b] for r in rs]; w=7 if b in hl else 3; al=1 if b in hl else 0.6
        ax.plot([0,1,2],ys,color=COLS[b],lw=w,alpha=al,zorder=3 if b in hl else 2,path_effects=[pe.withStroke(linewidth=w+3,foreground=BG)])
        for x,y,r in zip([0,1,2],ys,rs):
            ax.plot([x],[y],"o",ms=14,color=COLS[b],mec=FG,mew=1.5,zorder=5)
        ax.text(-0.05,ys[0],f"{pretty(b)}   {rk(0,b)}",ha="right",va="center",color=FG,fontsize=19,fontweight="bold" if b in hl else "normal")
        ax.text(1.0,ys[1]-0.38,rk(128,b),ha="center",va="bottom",color=MUT,fontsize=14)
        ax.text(2.05,ys[2],f"{rk(512,b)}   {pretty(b)}",ha="left",va="center",color=FG,fontsize=19,fontweight="bold" if b in hl else "normal")
    for x,lab in zip([0,1,2],["step on it","8 chunks","32 chunks"]):
        ax.text(x,-0.2,lab,ha="center",color=YELLOW,fontsize=30,fontweight="bold")
    f.text(0.03,0.97,"How the ranking moves when you can see",color=FG,fontsize=42,fontweight="bold",va="top")
    f.text(0.03,0.925,"Order by average walk. Text = the rank range the maths proves (a range means tied). Minecraft 26.3.",color=MUT,fontsize=20,va="top")
    save(f,S4B+"SPOILER_slopegraph_rank_0_8_32.png")

def table263():
    rows=[("mushroom_fields",),("windswept_gravelly_hills",),("stony_peaks",),("ice_spikes",),("eroded_badlands",),("pale_garden",),("mangrove_swamp",),("wooded_badlands",),("badlands",)]
    f=fig16(); ax=f.add_axes([0,0,1,1]); ax.set_xlim(0,1920); ax.set_ylim(1080,0); ax.axis("off")
    ax.text(80,70,"Rank and average walk from spawn, Minecraft 26.3",color=FG,fontsize=42,fontweight="bold",va="top")
    xs=[80,760,1150,1540]; hdr=["Biome","Step on it","8 chunks","32 chunks"]
    for x,h in zip(xs,hdr): ax.text(x,180,h,color=YELLOW,fontsize=32,fontweight="bold",va="top")
    for i,(b,) in enumerate(rows):
        y=250+i*88
        ax.add_patch(Rectangle((60,y-14),1800,78,facecolor="#22252C" if i%2==0 else BG,lw=0))
        ax.add_patch(Rectangle((80,y),40,40,facecolor=COLS[b],edgecolor="white",lw=1.5))
        ax.text(140,y+20,pretty(b),color=FG,fontsize=30,va="center")
        for x,r in zip(xs[1:],[0,128,512]):
            ax.text(x,y+20,f"{rk(r,b)},  {EPS[r][b][0]:,.0f}",color=FG,fontsize=30,va="center")
    save(f,S4B+"SPOILER_table_three_radii.png")

def pale_drop():
    old=[("mushroom_fields",149466),("pale_garden",114028),("windswept_gravelly_hills",94752),("stony_peaks",83782),("ice_spikes",75084),("eroded_badlands",70124),("mangrove_swamp",58577)]
    new=sorted(EPS[0].items(), key=lambda kv:-kv[1][0])[:7]
    for spoil in (False,True):
        f=fig16(); ax=f.add_axes([0,0,1,1]); ax.set_xlim(0,1920); ax.set_ylim(1080,0); ax.axis("off")
        ax.text(960,60,"Pale garden after the update",color=FG,fontsize=48,fontweight="bold",ha="center",va="top")
        for x,lab,lst in [(260,"1.21.4 (old generator)",old),(1180,"26.3 (current)",[(b,e) for b,(e,p) in new])]:
            ax.text(x,170,lab,color=YELLOW,fontsize=32,fontweight="bold",va="top")
            for i,(b,e) in enumerate(lst):
                y=250+i*105; hl=b=="pale_garden"
                nm=pretty(b) if (spoil or i>0) else "? ? ?"
                ax.add_patch(FancyBboxPatch((x,y),560,80,boxstyle="round,pad=0,rounding_size=14",facecolor=COLS[b] if (spoil or i>0) else GRID,alpha=0.9 if hl else 0.35,edgecolor="white" if hl else "none",lw=3))
                ax.text(x+20,y+40,f"#{i+1}  {nm}",color=FG,fontsize=30,fontweight="bold" if hl else "normal",va="center")
                ax.text(x+540,y+40,f"{e:,.0f}",color=FG,fontsize=25,va="center",ha="right")
        ax.annotate("",(1170,250+5*105+40),(830,250+1*105+40),arrowprops=dict(arrowstyle="-|>",color=PINK,lw=5,mutation_scale=40))
        save(f,S4+("SPOILER_" if spoil else "")+"pale_garden_drop_2_to_6"+("" if spoil else "_no1hidden")+".png")

def old_ranking():
    """The 1.21.4 ranking as highlighter bars on the notebook; the stamped one gets the red-pen correction."""
    from PIL import Image, ImageDraw
    old=[("mushroom_fields",149466),("pale_garden",114028),("windswept_gravelly_hills",94752),("stony_peaks",83782),("ice_spikes",75084),("eroded_badlands",70124),("mangrove_swamp",58577)]
    for stamp in (False,True):
        img=nb.paper(seed=11).convert("RGBA"); hi=Image.new("RGBA",img.size,(0,0,0,0))
        d=ImageDraw.Draw(img); hd=ImageDraw.Draw(hi)
        nb.text(d,(200,70),"my old ranking","hand",78); nb.underline(d,200,720,165,seed=3)
        nb.text(d,(760,95),"(the 1.21.4 generator)","note",36)
        x0,top,rowh,maxw=760,240,104,900
        for k,(b,v) in enumerate(old):
            y=top+k*rowh; w=maxw*v/old[0][1]
            nb.highlight(hd,(x0,y+6,x0+w,y+56),nb.GREEN if b=="pale_garden" else nb.YELLOW,seed=k)
            nb.text(d,(x0-30,y+30),f"#{k+1}  "+(pretty(b) if k else "???"),"hand",44,nb.INK,"rm")
            nb.text(d,(x0+w+22,y+30),f"{v:,}","hand",36,nb.INK,"lm")
        img=Image.alpha_composite(img,hi); d=ImageDraw.Draw(img)
        nb.circle(d,(500,top-6,760,top+66),nb.RED,4,seed=5)
        nb.text(d,(560,top-40),"secret (for now)","note",34,nb.RED,"lm")
        if stamp:
            nb.text(d,(1290,960),"WRONG version!!","hand",70,nb.RED,"mm")
            nb.underline(d,1000,1590,1010,nb.RED,5,seed=8)
            nb.circle(d,(740,70,1110,135),nb.RED,5,seed=9)
        path=S3+("old_ranking_1214_stamped.png" if stamp else "old_ranking_1214.png")
        img.convert("RGB").save(path); print("wrote",path)

if __name__=="__main__":
    ranking_chart(0,20,S4+"SPOILER_ranking_top20_step_on_it.png","Rarest biomes in Minecraft 26.3","Average walk from spawn until you step on it, 215,000 worlds. Range = proven, wrong with chance at most 1 in 500,000. Yellow = tie.")
    ranking_chart(0,56,S4+"SPOILER_ranking_all56_step_on_it.png","All 56 biomes, rarest first","Average walk from spawn, 215,000 worlds, Minecraft 26.3. Yellow ranks and brackets = ties.",h=21.6)
    ranking_chart(128,20,S4B+"SPOILER_ranking_top20_8chunks.png","Found within 8 chunks","Average walk from spawn until it is within 128 blocks, 10,000 worlds, 26.3.")
    ranking_chart(512,20,S4B+"SPOILER_ranking_top20_32chunks.png","Found within 32 chunks","Average walk from spawn until it is within 512 blocks, 10,000 worlds, 26.3.")
    for i,(_,b,e,p) in enumerate(R0[:5]): lower_third(i+1,b)
    spawn_bars()
    spawn_curves(["plains","desert","beach","ocean","river"],S1+"spawn_effect_vs_distance.png","Spawn only shapes the start of the walk")
    mushroom_payoff(); radius_bars(); slope(); table263(); pale_drop(); old_ranking()
