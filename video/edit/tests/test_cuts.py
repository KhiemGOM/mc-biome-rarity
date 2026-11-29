import pytest
from vo.cuts import parse_files, segments


def test_parse_files_with_in_points():
    assert parse_files("a/x.mp4@12.5; b/y.png") == [("a/x.mp4", 12.5), ("b/y.png", 0.0)]
    assert parse_files("") == []


def test_visual_holds_until_next_line_with_files():
    times = {"V001": (0, 4), "V002": (4, 9), "V003": (9, 12)}
    cuts = {"V001": "a.png", "V002": "", "V003": "b.png"}
    segs = segments(["V001", "V002", "V003"], times, cuts, end=15)
    assert segs == [("a.png", 0.0, 0, 9), ("b.png", 0.0, 9, 15)]


def test_two_files_split_the_slot_evenly():
    segs = segments(["V001"], {"V001": (0, 10)}, {"V001": "a.mp4; b.mp4@3"}, end=10)
    assert segs == [("a.mp4", 0.0, 0, 5), ("b.mp4", 3.0, 5, 10)]


def test_first_line_without_files_leaves_a_gap():
    segs = segments(["V001", "V002"], {"V001": (0, 2), "V002": (2, 5)}, {"V002": "a.png"}, end=5)
    assert segs == [("a.png", 0.0, 2, 5)]


def test_unknown_id_in_cuts_raises():
    with pytest.raises(KeyError, match="V999"):
        segments(["V001"], {"V001": (0, 1)}, {"V999": "a.png"}, end=1)


def test_line_missing_from_recording_is_skipped_not_fatal():
    times = {"V001": (0, 4), "V003": (4, 8)}
    segs = segments(["V001", "V002", "V003"], times, {"V001": "a.png", "V002": "b.png", "V003": "c.png"}, end=8)
    assert segs == [("a.png", 0.0, 0, 4), ("c.png", 0.0, 4, 8)]


def test_overlays_cover_only_their_own_line():
    from vo.cuts import overlay_segments
    times = {"V001": (0, 4), "V002": (4.3, 9), "V003": (9.2, 12)}
    segs = overlay_segments(["V001", "V002", "V003"], times, {"V002": "lt.png"})
    assert segs == [("lt.png", 0.0, 4.3, 9)]


def test_several_overlays_on_one_line_take_turns_not_overlap():
    # a lower third and a gag on the same line used to sit on top of each other on the overlay track
    from vo.cuts import overlay_segments
    times = {"V001": (0.0, 2.0), "V002": (2.0, 8.0)}
    segs = overlay_segments(["V001", "V002"], times, {"V002": "lt.png; gag.png"})
    assert segs == [("lt.png", 0.0, 2.0, 5.0), ("gag.png", 0.0, 5.0, 8.0)]


def test_single_overlay_still_covers_its_whole_line():
    from vo.cuts import overlay_segments
    segs = overlay_segments(["V001"], {"V001": (1.0, 4.0)}, {"V001": "lt.png"})
    assert segs == [("lt.png", 0.0, 1.0, 4.0)]


def test_segments_can_carry_line_keys():
    order = ["V001", "V002"]
    times = {"V001": (0.0, 2.0), "V002": (2.5, 5.0)}
    segs = segments(order, times, {"V001": "a.mp4;b.png"}, end=6.0, keys=True)
    assert [s[0] for s in segs] == ["V001#0", "V001#1"] and segs[0][1:] == ("a.mp4", 0.0, 0.0, 3.0)


def test_overlay_segments_keys_are_marked_as_overlays():
    from vo.cuts import overlay_segments
    segs = overlay_segments(["V001"], {"V001": (0.0, 2.0)}, {"V001": "gag.png"}, keys=True)
    assert segs == [("ov:V001#0", "gag.png", 0.0, 0.0, 2.0)]


# --- word anchors: a shot (or overlay) can start on the words that mention it
from vo.cuts import parse_entries, find_phrase, LEAD

W = {"V001": [("so", 0.0, 0.3), ("where", 0.3, 0.6), ("do", 0.6, 0.8), ("i", 0.8, 0.9), ("come", 0.9, 1.2),
              ("in", 1.2, 1.4), ("then", 3.0, 3.3), ("i", 3.3, 3.4), ("threw", 3.4, 3.7), ("215,000", 3.7, 5.0),
              ("worlds", 5.0, 5.4), ("at", 5.5, 5.6), ("it", 5.6, 5.8), ("proven", 8.0, 8.6)],
     "V002": [("sorry", 10.2, 10.6), ("camman", 10.6, 11.2)]}
T = {"V001": (0.0, 9.0), "V002": (10.0, 11.5)}


def test_parse_entries_reads_in_points_and_anchors():
    assert parse_entries("a.mp4@2~two hundred; b.png~proven; c.png") == [
        ("a.mp4", 2.0, "two hundred"), ("b.png", 0.0, "proven"), ("c.png", 0.0, "")]
    assert parse_files("a.mp4@2~two hundred; c.png") == [("a.mp4", 2.0), ("c.png", 0.0)]


def test_find_phrase_matches_numbers_however_they_are_written():
    assert find_phrase(W["V001"], "two hundred and fifteen thousand") == 3.7
    assert find_phrase(W["V001"], "come in") == 0.9
    assert find_phrase(W["V001"], "COME, in!") == 0.9


def test_find_phrase_missing_is_none():
    assert find_phrase(W["V001"], "mushroom fields") is None
    assert find_phrase([], "anything") is None


def test_anchored_shot_starts_on_its_words():
    segs = segments(["V001", "V002"], T, {"V001": "counter.mp4; worlds.mp4~215,000; end.png~proven", "V002": "s.png"},
                    end=12.0, words=W)
    assert segs[0] == ("counter.mp4", 0.0, 0.0, 3.7 - LEAD)
    assert segs[1] == ("worlds.mp4", 0.0, 3.7 - LEAD, 8.0 - LEAD)
    assert segs[2] == ("end.png", 0.0, 8.0 - LEAD, 10.0)


def test_unanchored_shots_share_the_time_between_anchors():
    segs = segments(["V001"], T, {"V001": "a.png; b.png; c.png~proven"}, end=9.0, words=W)
    cut = 8.0 - LEAD
    assert [round(s[2], 6) for s in segs] == [0.0, round(cut / 2, 6), round(cut, 6)]


def test_missing_anchor_falls_back_to_an_even_split_and_says_so():
    notes = []
    segs = segments(["V001"], T, {"V001": "a.png; b.png~mushroom fields"}, end=9.0, words=W, notes=notes)
    assert [s[2] for s in segs] == [0.0, 4.5]
    assert notes and "mushroom fields" in notes[0] and "V001" in notes[0]


def test_anchor_before_the_previous_one_is_ignored():
    notes = []
    segs = segments(["V001"], T, {"V001": "a.png; b.png~proven; c.png~come in"}, end=9.0, words=W, notes=notes)
    assert segs[1][2] == 8.0 - LEAD and segs[2][2] > segs[1][2]
    assert notes


def test_phrase_is_only_looked_for_in_its_own_line():
    notes = []
    segs = segments(["V001"], T, {"V001": "a.png; b.png~sorry camman"}, end=9.0, words=W, notes=notes)
    assert segs[1][2] == 4.5 and notes


def test_without_words_everything_works_as_before():
    assert segments(["V001"], {"V001": (0, 10)}, {"V001": "a.mp4~x; b.mp4@3~y"}, end=10) == [
        ("a.mp4", 0.0, 0, 5), ("b.mp4", 3.0, 5, 10)]


def test_anchored_overlay_starts_on_its_words_and_lasts_the_line():
    from vo.cuts import overlay_segments
    segs = overlay_segments(["V001"], T, {"V001": "gag.png~proven"}, words=W)
    assert segs == [("gag.png", 0.0, 8.0 - LEAD, 9.0)]


# --- words on the edit timeline
from vo.cuts import edit_words


def test_words_move_with_their_take_into_the_edit():
    words = [("hello", 10.0, 10.4), ("there", 10.5, 10.9), ("next", 12.0, 12.3)]
    got = edit_words(words, take=(10.0, 10.9), edit_start=100.0, pad=0.06)
    assert got == [("hello", 100.06, 100.46), ("there", 100.56, 100.96)]


# whisper's own habits: numbers split into pieces, glued words, US spelling
def test_numbers_whisper_splits_into_pieces_still_match():
    ws = [("threw", 1.0, 1.2), ("215", 1.3, 1.8), (",000", 1.8, 2.2), ("worlds", 2.2, 2.6)]
    assert find_phrase(ws, "two hundred and fifteen thousand") == 1.3
    ws = [("peaks", 0.5, 0.9), ("84", 1.0, 1.3), ("000", 1.3, 1.6), ("blocks", 1.6, 2.0)]
    assert find_phrase(ws, "eighty-four thousand blocks") == 1.0
    ws = [("fields.", 0.0, 0.5), ("150", 0.6, 1.0), (",000", 1.0, 1.4), ("blocks.", 1.4, 1.9)]
    assert find_phrase(ws, "a hundred and fifty thousand") == 0.6


def test_grey_and_gray_are_the_same_word():
    assert find_phrase([("a", 0.0, 0.1), ("gray", 0.1, 0.4), ("mountain", 0.4, 0.9)], "grey mountain") == 0.1


def test_glued_words_match_loosely():
    ws = [("more", 0.0, 0.2), ("a", 0.2, 0.3), ("2b2thack", 0.3, 0.9), ("client", 0.9, 1.3), ("bot.", 1.3, 1.6)]
    assert find_phrase(ws, "hack client") == 0.3


def test_loose_matching_does_not_invent_a_match():
    ws = [("so", 0.0, 0.2), ("where", 0.2, 0.5), ("do", 0.5, 0.6), ("i", 0.6, 0.7), ("come", 0.7, 0.9), ("in", 0.9, 1.0)]
    assert find_phrase(ws, "mushroom fields") is None
    assert find_phrase(ws, "hack client") is None
