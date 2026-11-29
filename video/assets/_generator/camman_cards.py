"""Cold-open cards for camman18's videos: the short itself playing (muted) over a blurred copy, with its real title,
channel and date big on screen. Plus V001's wall: all five shorts playing side by side, each titled.
Replaces the YouTube auto-thumbnails, which are random frames with no title.
Run from this folder:  python camman_cards.py   ->  ../00_cold_open/camman18/cards/camman_*.mp4"""
import json, os, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "00_cold_open", "camman18")
OUT = os.path.join(SRC, "cards")
sys.path.insert(0, HERE)
import nbstyle as nb  # noqa: E402
FONT = nb.font_path("hand")
W, H, FPS, LENGTH = 1920, 1080, 60, 14.0
YELLOW, WHITE = nb.YELLOW, nb.INK
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()

# video id -> where its card starts playing. Picked by eye: the stretch after the line we quote, no mushroom fields
# around the eroded badlands reveal (HVfXIyuudTY 34-38 s), no "subscribe" end screens.
STARTS = {"RTu-RkcdXpE": 8.0, "d9Xmt9vhyRY": 8.0, "12UgiwOo28k": 2.0, "ZnfLg6UiDYw": 8.0, "HVfXIyuudTY": 10.0}


def wrap_title(title, max_w, sizes=(96, 88, 80, 72, 64, 56, 48, 40), max_lines=4):
    """-> (font size, lines): the biggest size whose word-wrapped lines each fit max_w, in at most max_lines lines.
    Falls back to the smallest size (a single word wider than max_w gets its own line)."""
    from PIL import ImageFont
    words = title.split()
    for size in sizes:
        f = ImageFont.truetype(FONT, size)
        lines, cur = [], ""
        for w in words:
            nxt = (cur + " " + w).strip()
            if cur and f.getlength(nxt) > max_w:
                lines.append(cur)
                cur = w
            else:
                cur = nxt
        lines.append(cur)
        if len(lines) <= max_lines and all(f.getlength(l) <= max_w for l in lines):
            return size, lines
    return size, lines


def fmt_date(yyyymmdd):
    if len(yyyymmdd) != 8 or not yyyymmdd.isdigit() or not 1 <= int(yyyymmdd[4:6]) <= 12:
        raise ValueError(f"not a YYYYMMDD date: {yyyymmdd!r}")
    return f"{MONTHS[int(yyyymmdd[4:6]) - 1]} {yyyymmdd[:4]}"


def clamp_start(start, length, dur):
    """Start point moved back so `length` seconds of footage follow it, never before 0."""
    return max(0.0, min(start, dur - length))


def wall_layout(n, w, h, tile_h, gap=28, margin=40, text_h=200):
    """n 9:16 tiles in a centred row, shrunk to fit the width and leave text_h below for titles. -> [(x, y, w, h)]."""
    tile_h = min(tile_h, h - text_h - 2 * margin, (w - 2 * margin - gap * (n - 1)) * 16 / 9 / n)
    tw = tile_h * 9 / 16
    x0 = (w - (n * tw + gap * (n - 1))) / 2
    y0 = (h - tile_h - text_h) / 2
    return [(round(x0 + k * (tw + gap)), round(y0), round(tw), round(tile_h)) for k in range(n)]


def videos():
    """[(id, mp4 path, title, 'Mon YYYY', duration)] in upload order, from the yt-dlp .info.json files."""
    out = []
    for f in sorted(os.listdir(SRC)):
        if f.endswith(".info.json"):
            info = json.load(open(os.path.join(SRC, f), encoding="utf-8"))
            mp4 = os.path.join(SRC, f[:-len(".info.json")] + ".mp4")
            out.append((info["id"], mp4, info["title"], fmt_date(info["upload_date"]), float(info["duration"])))
    return out


def _text_png(path, draw_fn):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(img))
    img.save(path)


def _shadowed(d, xy, text, font, fill, anchor="la"):
    x, y = xy
    for dx, dy in ((4, 4), (2, 2)):
        d.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 170), anchor=anchor)
    d.text((x, y), text, font=font, fill=fill, anchor=anchor)


def card_text(title, date, panel=(130, 1090)):
    """Draw function for one card: 'camman18 · Apr 2021' in yellow above the title, vertically centred."""
    from PIL import ImageFont

    def draw(d):
        for x in range(0, 1200, 8):  # dark wash behind the text, fading out toward the video
            d.rectangle([x, 0, x + 8, H], fill=nb.PAPER + (int(190 * (1 - x / 1200) ** 1.5),))
        x0, x1 = panel
        size, lines = wrap_title(title, x1 - x0)
        f, small = ImageFont.truetype(FONT, size), nb.font("note", 50)
        lh = round(size * 1.15)
        top = (H - (70 + lh * len(lines))) / 2
        _shadowed(d, (x0, top), f"camman18 · {date}", small, YELLOW)
        for k, l in enumerate(lines):
            _shadowed(d, (x0, top + 70 + k * lh), l, f, WHITE)
    return draw


def ff(*a):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)


def enc(out):
    return ["-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-t", f"{LENGTH:.3f}", out]


def render_card(vid, tmp):
    vid_id, mp4, title, date, dur = vid
    out = os.path.join(OUT, f"camman_card_{vid_id}.mp4")
    png = os.path.join(tmp, f"{vid_id}.png")
    _text_png(png, card_text(title, date))
    fh = 960
    fw = round(fh * 9 / 16)
    ss = clamp_start(STARTS.get(vid_id, 0.0), LENGTH, dur)
    fc = (f"[0:v]fps={FPS},split[a][b];"
          f"[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=30:3,eq=brightness=-0.42[bg];"
          f"[b]scale={fw}:{fh}[fg];[bg][fg]overlay={W - 150 - fw}:{(H - fh) // 2}[v0];"
          f"[v0][1:v]overlay=0:0,format=yuv420p[v]")
    ff("-ss", f"{ss:.3f}", "-i", mp4, "-loop", "1", "-i", png, "-filter_complex", fc, "-map", "[v]", *enc(out))
    return out


def render_wall(vids, tmp):
    from PIL import ImageFont
    out = os.path.join(OUT, "camman_wall.mp4")
    tiles = wall_layout(len(vids), W, H, tile_h=640)
    png = os.path.join(tmp, "wall.png")

    def draw(d):
        for (x, y, w, h), (_, _, title, date, _) in zip(tiles, vids):
            size, lines = wrap_title(title, w, sizes=(34, 30, 26), max_lines=3)
            f, small = ImageFont.truetype(FONT, size), nb.font("note", 30)
            ty = y + h + 18
            _shadowed(d, (x + w / 2, ty), date, small, YELLOW, anchor="ma")
            for k, l in enumerate(lines):
                _shadowed(d, (x + w / 2, ty + 40 + k * round(size * 1.2)), l, f, WHITE, anchor="ma")
    _text_png(png, draw)
    bgp = os.path.join(tmp, "paper.png"); nb.paper(margin=False).save(bgp)
    args, fc, last = [], [], "c0"
    for k, ((vid_id, mp4, _, _, dur), (x, y, w, h)) in enumerate(zip(vids, tiles)):
        args += ["-ss", f"{clamp_start(STARTS.get(vid_id, 0.0), LENGTH, dur):.3f}", "-i", mp4]
        fc.append(f"[{k}:v]fps={FPS},scale={w}:{h}[t{k}];[{last}][t{k}]overlay={x}:{y}:shortest=1[c{k + 1}]")
        last = f"c{k + 1}"
    args += ["-loop", "1", "-i", png, "-loop", "1", "-framerate", str(FPS), "-i", bgp]
    fc.insert(0, f"[{len(vids) + 1}:v]fps={FPS},format=yuv420p[c0]")
    fc.append(f"[{last}][{len(vids)}:v]overlay=0:0,format=yuv420p[v]")
    ff(*args, "-filter_complex", ";".join(fc), "-map", "[v]", *enc(out))
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    vids = videos()
    with tempfile.TemporaryDirectory() as tmp:
        for v in vids:
            print("wrote", render_card(v, tmp))
        print("wrote", render_wall(vids, tmp))


if __name__ == "__main__":
    main()
