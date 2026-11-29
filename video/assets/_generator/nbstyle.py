"""The video's one look: a dark grid notebook written in gel pens. White ink for text and lines, coral red for
corrections and jokes, bright highlighter (yellow, green for "the one we're talking about") for bars.
Every generator draws through this module, so the whole video stays consistent. Works on Windows and in WSL.

Fonts are named in FONT_FILES; to change the handwriting everywhere, change it there and re-run the generators."""
import glob, io, math, os, random

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 1920, 1080
PAPER = (24, 26, 31)
GRID, GRID5 = (44, 48, 56), (62, 68, 80)    # every 40 px, every 200 px
MARGIN, MARGIN_X = (150, 62, 70), 150
INK = (226, 232, 245)      # white gel pen: text, axes, lines
PENCIL = (150, 158, 175)   # quieter notes, units, sources
RED = (255, 107, 107)      # corrections, circles, the joke
BLUE = (110, 180, 255)     # a second pen, for a second series
YELLOW = (250, 214, 40)    # highlighter
GREEN = (90, 230, 130)     # highlighter for the thing we're talking about
HI_ALPHA = 215

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
FONT_FILES = {
    "hand": ["KGPrimaryPenmanship.ttf"],   # headings, labels, numbers
    "note": ["Inkfree.ttf"],               # scribbled side notes
}


def _font_dirs():
    dirs = [os.path.join(REPO, "video", "edit", ".tools", "fonts"), "C:/Windows/Fonts", "/mnt/c/Windows/Fonts"]
    if os.environ.get("LOCALAPPDATA"):
        dirs.append(os.path.join(os.environ["LOCALAPPDATA"], "Microsoft", "Windows", "Fonts"))
    dirs += glob.glob("/mnt/c/Users/*/AppData/Local/Microsoft/Windows/Fonts")
    return dirs


def font_path(kind):
    for name in FONT_FILES[kind]:
        for d in _font_dirs():
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    raise FileNotFoundError(f"font for {kind!r} not found: {', '.join(FONT_FILES[kind])} (looked in {', '.join(_font_dirs())})")


_cache = {}


def font(kind, size):
    k = (kind, size)
    if k not in _cache:
        _cache[k] = ImageFont.truetype(font_path(kind), size)
    return _cache[k]


def hexc(c):
    return "#%02x%02x%02x" % tuple(int(v) for v in c[:3])


def contrast(a, b):
    """WCAG contrast ratio of two sRGB colours."""
    def lum(c):
        v = [x / 255 for x in c[:3]]
        v = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in v]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# ---------------------------------------------------------------- paper
def paper(w=W, h=H, seed=0, margin=True, grid=40):
    img = Image.new("RGB", (w, h), PAPER)
    d = ImageDraw.Draw(img)
    for x in range(0, w, grid):
        d.line([(x, 0), (x, h)], fill=GRID5 if x % (5 * grid) == 0 else GRID, width=1)
    for y in range(0, h, grid):
        d.line([(0, y), (w, y)], fill=GRID5 if y % (5 * grid) == 0 else GRID, width=1)
    if margin:
        d.line([(MARGIN_X, 0), (MARGIN_X, h)], fill=MARGIN, width=3)
    a = np.asarray(img).astype(np.int16)
    a = a + np.random.default_rng(seed).normal(0, 3.5, (h, w))[..., None]
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def on_paper(rgba, seed=0, margin=True):
    """An RGBA drawing composited onto a fresh page."""
    base = paper(rgba.width, rgba.height, seed, margin).convert("RGBA")
    return Image.alpha_composite(base, rgba.convert("RGBA")).convert("RGB")


# ---------------------------------------------------------------- pens
def wobble_points(pts, amp=2.0, seed=0, step=12):
    rnd = random.Random(seed)
    out = []
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / step))
        for k in range(n):
            t = k / n
            out.append((x0 + (x1 - x0) * t + rnd.uniform(-amp, amp), y0 + (y1 - y0) * t + rnd.uniform(-amp, amp)))
    out.append(tuple(pts[-1]))
    return out


def pen(d, pts, fill=INK, width=4, amp=2.0, seed=0):
    d.line(wobble_points(pts, amp, seed), fill=fill, width=width, joint="curve")


def underline(d, x0, x1, y, fill=INK, width=4, seed=0):
    pen(d, [(x0, y), (x1, y - 4)], fill, width, 2.0, seed)


def circle(d, box, fill=RED, width=5, seed=0, turns=1.15):
    """Hand-drawn loop around box, overshooting a little like a real pen."""
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    pts = []
    for k in range(int(80 * turns)):
        a = -2.2 + 2 * math.pi * k / 80
        r = 1 + rnd.uniform(-0.03, 0.03) + 0.04 * k / 80
        pts.append((cx + rx * r * math.cos(a), cy + ry * r * math.sin(a)))
    d.line(pts, fill=fill, width=width, joint="curve")


def arrow(d, a, b, fill=INK, width=4, seed=0, head=18):
    pen(d, [a, b], fill, width, 1.5, seed)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    for s in (-1, 1):
        t = ang + math.pi + s * 0.45
        pen(d, [b, (b[0] + head * math.cos(t), b[1] + head * math.sin(t))], fill, width, 0.8, seed + s)


def highlight(d, box, color=YELLOW, seed=0, alpha=HI_ALPHA):
    """Highlighter bar: overlapping strokes with ragged ends, on an RGBA layer's Draw."""
    x0, y0, x1, y1 = box
    rnd = random.Random(seed)
    h = y1 - y0
    n = max(2, int(h / 10))
    sw = max(6, int(h / n * 1.8))
    for j in range(n):
        yy = y0 + sw / 2 + (h - sw) * j / max(1, n - 1) + rnd.uniform(-1.5, 1.5)
        yy = min(max(yy, y0 + sw / 2 - 2), y1 - sw / 2 + 2)
        d.line([(x0 + rnd.uniform(-2, 6), yy), (x1 + rnd.uniform(-8, 6), yy + rnd.uniform(-2, 2))],
               fill=tuple(color[:3]) + (alpha,), width=sw)


def text(d, xy, s, kind="hand", size=40, fill=INK, anchor="la", **kw):
    d.text(xy, s, font=font(kind, size), fill=fill, anchor=anchor, **kw)


def strip(w, h, seed=0, tape=True):
    """A torn scrap of the notebook page (RGBA): for lower thirds and labels over footage."""
    pg = paper(w + 40, h + 40, seed, margin=False).convert("RGBA")
    mask = Image.new("L", pg.size, 0)
    md = ImageDraw.Draw(mask)
    rnd = random.Random(seed)
    bottom = [(x, h + 20 - rnd.uniform(0, 14)) for x in range(20, w + 21, 14)]
    md.polygon([(20, 20), (w + 20, 20)] + bottom[::-1], fill=255)
    pg.putalpha(mask)
    if tape:
        td = ImageDraw.Draw(pg)
        td.polygon([(60, 6), (230, 14), (226, 60), (56, 52)], fill=(235, 200, 120, 200))
    return pg


# ---------------------------------------------------------------- matplotlib
def mpl_family(kind):
    from matplotlib import font_manager
    p = font_path(kind)
    font_manager.fontManager.addfont(p)
    return font_manager.FontProperties(fname=p).get_name()


def mpl_setup(sketch=(1.2, 120, 2.0)):
    """rcParams for charts on the notebook: hand font, ink colours, slightly wobbly lines (path.sketch)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fam = mpl_family("hand")
    mpl_family("note")
    plt.rcParams.update({
        "font.family": [fam], "font.size": 18, "text.color": hexc(INK), "axes.labelcolor": hexc(INK),
        "axes.edgecolor": hexc(INK), "xtick.color": hexc(INK), "ytick.color": hexc(INK),
        "axes.facecolor": "none", "figure.facecolor": "none", "savefig.facecolor": "none",
        "grid.color": hexc(GRID5), "axes.linewidth": 2.0, "lines.linewidth": 3.0, "path.sketch": sketch,
        "axes.spines.top": False, "axes.spines.right": False,
    })


def save_fig(fig, path, transparent=False, margin=True, seed=0):
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    fig.savefig(buf, format="png", transparent=True, dpi=fig.dpi)
    plt.close(fig)
    buf.seek(0)
    im = Image.open(buf).convert("RGBA")
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    (im if transparent else on_paper(im, seed, margin)).save(path)
    print("wrote", path)
