"""Layout for the camman18 title cards. Run: python -m pytest -q test_camman_cards.py (from this folder)."""
import pytest
from PIL import ImageFont

from camman_cards import FONT, clamp_start, fmt_date, wall_layout, wrap_title

font = lambda s: ImageFont.truetype(FONT, s)


def test_short_title_stays_one_line_at_full_size():
    size, lines = wrap_title("The Rarest Biome in Minecraft", 2000, sizes=(90, 70))
    assert size == 90 and lines == ["The Rarest Biome in Minecraft"]


def test_long_title_wraps_and_every_line_fits():
    t = "the REAL, real, real rarest biome in Minecraft..."
    size, lines = wrap_title(t, 860)
    assert len(lines) > 1 and " ".join(lines) == t
    assert all(font(size).getlength(l) <= 860 for l in lines)


def test_font_shrinks_when_lines_would_run_out():
    t = "the REAL, real, real rarest biome in Minecraft..."
    big, _ = wrap_title(t, 2000, sizes=(90, 60), max_lines=4)
    # a panel width where 90 px needs more than 3 lines but 60 px fits in 3 (found from the font's own metrics, so the
    # test holds whichever handwriting font nbstyle uses)
    lines_at = lambda size, w: len(wrap_title(t, w, sizes=(size,), max_lines=99)[1])
    w = next(w for w in range(200, 2000, 10) if lines_at(90, w) > 3 and lines_at(60, w) <= 3)
    small, lines = wrap_title(t, w, sizes=(90, 60), max_lines=3)
    assert small < big and len(lines) <= 3


def test_one_word_wider_than_the_panel_still_returns_something():
    size, lines = wrap_title("Supercalifragilistic", 100, sizes=(90, 40))
    assert lines == ["Supercalifragilistic"] and size == 40


def test_date_reads_like_a_person_wrote_it():
    assert fmt_date("20210427") == "Apr 2021"
    assert fmt_date("20261118") == "Nov 2026"


def test_bad_date_is_an_error():
    with pytest.raises(ValueError):
        fmt_date("2021-04")


def test_start_is_kept_when_there_is_room():
    assert clamp_start(5.0, 16.0, 45.0) == 5.0


def test_start_moves_back_so_the_card_never_runs_out_of_footage():
    assert clamp_start(30.0, 16.0, 40.0) == pytest.approx(24.0)


def test_video_shorter_than_the_card_starts_at_zero():
    assert clamp_start(3.0, 16.0, 10.0) == 0.0


def test_wall_tiles_fit_the_frame_without_overlapping():
    tiles = wall_layout(5, 1920, 1080, tile_h=600)
    assert len(tiles) == 5
    for x, y, w, h in tiles:
        assert x >= 0 and x + w <= 1920 and y >= 0 and y + h <= 1080 and h == 600
        assert w == pytest.approx(600 * 9 / 16, abs=1)
    for (x0, _, w0, _), (x1, _, _, _) in zip(tiles, tiles[1:]):
        assert x0 + w0 < x1


def test_wall_is_centred():
    tiles = wall_layout(5, 1920, 1080, tile_h=600)
    left, right = tiles[0][0], 1920 - (tiles[-1][0] + tiles[-1][2])
    assert abs(left - right) <= 2


def test_wall_shrinks_tiles_that_would_not_fit():
    tiles = wall_layout(5, 1920, 1080, tile_h=1000)
    assert tiles[-1][0] + tiles[-1][2] <= 1920 and tiles[0][3] < 1000
