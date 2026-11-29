"""Title card for the cold open (no spoiler), in the video's dark-notebook look (video/assets/_generator/nbstyle.py).

Writes to video/assets/00_cold_open/:
  title_card.png        on the notebook page
  title_card_alpha.png  transparent, to lay over footage (V2)
  title_card_anim.mp4   4 s, 60 fps: each line gets written in left to right, then the red underlines, then hold
"""
import os, subprocess, sys, tempfile
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "assets", "_generator"))
import nbstyle as nb  # noqa: E402

OUT = os.path.join(HERE, "..", "assets", "00_cold_open")
W, H = nb.W, nb.H
LINES = [  # (parts, font kind, size, centre y)
    ([("I found the ", nb.INK), ("RAREST", nb.YELLOW), (" biome in Minecraft...", nb.INK)], "hand", 92, 360),
    ([("MATHEMATICALLY", nb.YELLOW)], "hand", 190, 540),
    ([("Minecraft Java 26.3   |   215,000 worlds", nb.PENCIL)], "note", 44, 770),
]


def line_layer(i):
    """One line, fully written, on a transparent layer, plus its x extent."""
    parts, kind, size, y = LINES[i]
    f = nb.font(kind, size)
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    tw = sum(f.getlength(s) for s, _ in parts)
    x0 = (W - tw) / 2
    x = x0
    if i == 0:  # highlighter stroke under RAREST
        hx = x0 + f.getlength(parts[0][0])
        nb.highlight(d, (hx - 4, y + 34, hx + f.getlength("RAREST") + 4, y + 50), nb.YELLOW, seed=2)
    for s, col in parts:
        d.text((x, y), s, font=f, fill=col + (255,), anchor="lm", stroke_width=4 if i == 1 else 0,
               stroke_fill=nb.PAPER + (255,))
        x += f.getlength(s)
    return img, x0, x0 + tw


def underlines():
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    _, x0, x1 = line_layer(1)
    nb.underline(d, x0, x1, 650, nb.RED + (255,), 8, seed=4)
    nb.underline(d, x0 + 40, x1 - 30, 678, nb.RED + (255,), 6, seed=5)
    return img


def layer(t):
    """The card at time t (seconds) on a transparent background: lines written in, 0.45 s each."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for i in range(len(LINES)):
        a = max(0.0, min(1.0, (t - 0.15 - 0.45 * i) / 0.45))
        if a <= 0:
            continue
        full, x0, x1 = line_layer(i)
        cut = int(x0 + (x1 - x0 + 20) * a)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rectangle([0, 0, cut, H], fill=255)
        full.putalpha(Image.composite(full.getchannel("A"), mask, mask))
        img.alpha_composite(full)
    u = max(0.0, min(1.0, (t - 1.6) / 0.35))
    if u > 0:
        ul = underlines()
        _, x0, x1 = line_layer(1)
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rectangle([0, 0, int(x0 + (x1 - x0 + 40) * u), H], fill=255)
        ul.putalpha(Image.composite(ul.getchannel("A"), mask, mask))
        img.alpha_composite(ul)
    return img


def main():
    os.makedirs(OUT, exist_ok=True)
    full = layer(99)
    full.save(os.path.join(OUT, "title_card_alpha.png"))
    bg = nb.paper(seed=21).convert("RGBA")
    Image.alpha_composite(bg, full).convert("RGB").save(os.path.join(OUT, "title_card.png"))
    fps, secs = 60, 4
    with tempfile.TemporaryDirectory() as tmpd:
        for k in range(fps * secs):
            Image.alpha_composite(bg, layer(k / fps)).convert("RGB").save(os.path.join(tmpd, f"{k:04d}.png"))
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", os.path.join(tmpd, "%04d.png"),
                        "-c:v", "libx264", "-crf", "16", "-pix_fmt", "yuv420p", os.path.join(OUT, "title_card_anim.mp4")], check=True)
    print("wrote title_card.png, title_card_alpha.png, title_card_anim.mp4 to", os.path.normpath(OUT))


if __name__ == "__main__":
    sys.exit(main())
