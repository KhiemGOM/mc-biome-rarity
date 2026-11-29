"""The shared dark-notebook style. Run: python -m pytest -q test_nbstyle.py (from this folder)."""
import numpy as np
import pytest
from PIL import Image, ImageDraw

import nbstyle as nb


# fonts
def test_every_font_kind_is_found():
    for kind in nb.FONT_FILES:
        assert nb.font(kind, 40).getlength("Stony peaks") > 0


def test_missing_font_names_the_file(monkeypatch):
    monkeypatch.setitem(nb.FONT_FILES, "hand", ["NoSuchFont-123.ttf"])
    with pytest.raises(FileNotFoundError, match="NoSuchFont-123.ttf"):
        nb.font_path("hand")


# paper
def test_paper_is_full_hd_and_mostly_paper_coloured():
    a = np.asarray(nb.paper())
    assert a.shape == (1080, 1920, 3)
    assert np.abs(np.median(a.reshape(-1, 3), axis=0) - nb.PAPER).max() <= 6


def test_paper_has_grid_lines_lighter_than_the_paper():
    a = np.asarray(nb.paper(margin=False)).astype(int)
    on, off = a[:, 400].mean(), a[:, 420].mean()   # 400 is a grid line (every 40, bold every 200), 420 is not
    assert on > off + 8


def test_margin_line_only_when_asked():
    with_m = np.asarray(nb.paper(margin=True)).astype(int)
    no_m = np.asarray(nb.paper(margin=False)).astype(int)
    col = lambda a: a[:, nb.MARGIN_X]
    assert (col(with_m)[:, 0] - col(with_m)[:, 2]).mean() > 30    # reddish
    assert abs((col(no_m)[:, 0] - col(no_m)[:, 2]).mean()) < 10


def test_paper_is_the_same_for_the_same_seed():
    assert np.array_equal(np.asarray(nb.paper(seed=3)), np.asarray(nb.paper(seed=3)))


# pens
def test_wobbly_line_starts_and_ends_on_its_points_and_stays_close():
    pts = nb.wobble_points([(100, 100), (900, 100)], amp=3, seed=1)
    assert pts[0] == pytest.approx((100, 100), abs=3.01) and pts[-1] == (900, 100)
    assert all(abs(y - 100) <= 3.01 and 97 <= x <= 903 for x, y in pts)
    assert pts == nb.wobble_points([(100, 100), (900, 100)], amp=3, seed=1)


def test_highlighter_stays_inside_its_box():
    layer = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    nb.highlight(ImageDraw.Draw(layer), (500, 300, 900, 360), nb.YELLOW, seed=2)
    a = np.asarray(layer)[..., 3]
    ys, xs = np.nonzero(a)
    assert xs.min() >= 500 - 12 and xs.max() <= 900 + 12 and ys.min() >= 300 - 10 and ys.max() <= 360 + 10
    assert (a[310:350, 520:880] > 0).mean() > 0.9   # and actually fills it


# compositing
def test_overlay_on_paper_keeps_marks_and_shows_paper_elsewhere():
    ov = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    ImageDraw.Draw(ov).rectangle([800, 400, 1000, 600], fill=nb.RED + (255,))
    out = np.asarray(nb.on_paper(ov)).astype(int)
    assert tuple(out[500, 900]) == nb.RED
    assert np.abs(out[100, 1700] - nb.PAPER).max() <= 30


# colours: everything drawn on the paper must read clearly
@pytest.mark.parametrize("name,minimum", [("INK", 7.0), ("PENCIL", 4.5), ("RED", 4.5), ("BLUE", 4.5),
                                          ("YELLOW", 4.5), ("GREEN", 4.5)])
def test_pens_have_contrast_on_the_paper(name, minimum):
    assert nb.contrast(getattr(nb, name), nb.PAPER) >= minimum


def test_ink_text_reads_on_a_highlighter_bar():
    assert nb.contrast(nb.PAPER, nb.YELLOW) >= 4.5 and nb.contrast(nb.PAPER, nb.GREEN) >= 4.5


# matplotlib
def test_matplotlib_uses_the_hand_font_and_ink():
    import matplotlib.pyplot as plt
    nb.mpl_setup()
    assert plt.rcParams["font.family"][0] == nb.mpl_family("hand")
    assert plt.rcParams["text.color"] == nb.hexc(nb.INK)


def test_saved_figure_is_full_hd_on_paper_or_transparent(tmp_path):
    import matplotlib.pyplot as plt
    nb.mpl_setup()
    for transparent in (False, True):
        f = plt.figure(figsize=(19.2, 10.8), dpi=100)
        f.text(0.5, 0.5, "hi", fontsize=60)
        p = tmp_path / f"t{transparent}.png"
        nb.save_fig(f, str(p), transparent=transparent)
        im = Image.open(p)
        assert im.size == (1920, 1080)
        if transparent:
            assert im.mode == "RGBA" and im.getpixel((5, 5))[3] == 0
        else:
            assert np.abs(np.asarray(im.convert("RGB"))[5, 1900].astype(int) - nb.PAPER).max() <= 30


def test_tall_figure_keeps_its_size(tmp_path):
    # the all-56 ranking is 1920x2160 and pans vertically in the edit: never squash it
    import matplotlib.pyplot as plt
    nb.mpl_setup()
    f = plt.figure(figsize=(19.2, 21.6), dpi=100)
    p = tmp_path / "tall.png"
    nb.save_fig(f, str(p))
    assert Image.open(p).size == (1920, 2160)
