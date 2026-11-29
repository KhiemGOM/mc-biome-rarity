"""Shared data and chart helpers for charts.py, maps.py, simple.py, dotgrid.py. Look: nbstyle.py (dark notebook).
Paths are relative to this repo; numbers come from out/certwalk263_*/ (report.md, order.md, spawnratio.md)."""
import re, os, sys, math, numpy as np, matplotlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import nbstyle as nb
nb.mpl_setup()
import matplotlib.pyplot as plt
BG = nb.hexc(nb.PAPER); FG = nb.hexc(nb.INK); MUT = nb.hexc(nb.PENCIL); GRID = nb.hexc(nb.GRID5)
YELLOW = ORANGE = nb.hexc(nb.YELLOW); GREEN = nb.hexc(nb.GREEN); RED = PINK = nb.hexc(nb.RED)
BLUE = TEAL = nb.hexc(nb.BLUE); PURPLE = "#B49BFF"
REPO = nb.REPO
OUT = os.path.join(REPO, "video", "assets") + "/"
VIZDIR = os.environ.get("VIZDIR", os.path.expanduser("~/viz2"))   # Cubiomes helper (viz.c), WSL only
_RES = {"mc263_r0_report.md": "certwalk263_r0/report.md", "mc263_r0_order.md": "certwalk263_r0/order.md",
        "mc263_r0_spawnratio.md": "certwalk263_r0/spawnratio.md",
        "mc263_r128_512_report.md": "certwalk263_r128_512/report.md", "mc263_r128_512_order.md": "certwalk263_r128_512/order.md"}
def res(fn): return os.path.join(REPO, "out", _RES[fn])
NAMES={}; COLS={}
for l in open(os.path.join(HERE, "names.csv")):
    i,n,r,g,b=l.strip().split(","); NAMES[int(i)]=n; COLS[n]=(int(r)/255,int(g)/255,int(b)/255)
INV={v:k for k,v in NAMES.items()}
def pretty(n): return n.replace("_"," ").capitalize()
def num(s): return float(s.replace(",",""))
def report(fn):
    """{section_radius: [(rank_str, biome, E, eps)]}"""
    out={}; cur=None
    for l in open(res(fn)):
        m=re.match(r"## Sight radius (\d+)",l)
        if m: cur=int(m.group(1)); out[cur]=[]; continue
        if cur is not None and re.match(r"\| \d",l):
            c=[x.strip() for x in l.strip().strip("|").split("|")]
            out[cur].append((c[0],c[1],num(c[2]),num(c[3])))
    return out
def order(fn):
    out={}; cur=None
    for l in open(res(fn)):
        m=re.match(r"## Sight radius (\d+)",l)
        if m: cur=int(m.group(1)); out[cur]={}; continue
        if cur is not None and re.match(r"\| \d",l):
            c=[x.strip() for x in l.strip().strip("|").split("|")]
            rk=[int(x) for x in re.findall(r"\d+",c[0])]
            out[cur][c[1]]=(rk[0],rk[-1],num(c[2]))
    return out
R0=report("mc263_r0_report.md")[0]
RR=report("mc263_r128_512_report.md")
EPS={0:{b:(e,p) for _,b,e,p in R0},128:{b:(e,p) for _,b,e,p in RR[128]},512:{b:(e,p) for _,b,e,p in RR[512]}}
ORD={0:order("mc263_r0_order.md")[0], **order("mc263_r128_512_order.md")}
def rk(r,b):
    a,z,_=ORD[r][b]; return f"#{a}" if a==z else f"{a} to {z}"
SPRINT=5.612
def hours(d): return d/SPRINT/3600
def fig16():
    return plt.figure(figsize=(19.2,10.8),dpi=100)
def save(f,path,transparent=False):
    nb.save_fig(f,path,transparent=transparent,margin=False)
def style(ax):
    ax.set_facecolor("none")
    for sp in ("top","right"): ax.spines[sp].set_visible(False)
    for sp in ("left","bottom"): ax.spines[sp].set_color(FG)
    ax.tick_params(colors=FG,labelsize=21)
