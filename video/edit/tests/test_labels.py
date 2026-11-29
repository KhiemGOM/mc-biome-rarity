import array, json
import pytest
from vo.labels import parse_getinfo, takes_from_labels, speech_bounds, join_labels

IDS = ["V001", "V002", "V003"]
SR = 1000  # small sample rate keeps the synthetic audio tiny


def tone(sec, amp=8000):
    return [amp if i % 2 else -amp for i in range(int(sec * SR))]


def silence(sec, amp=0):
    return [amp] * int(sec * SR)


# --- parse_getinfo: Audacity "GetInfo: Type=Labels Format=JSON" -> sorted [(t, text)]

def test_parse_getinfo_basic():
    raw = json.dumps([[1, [[2.5, 2.5, "V002"], [0.5, 0.5, "V001"]]]])
    assert parse_getinfo(raw) == [(0.5, "V001"), (2.5, "V002")]


def test_parse_getinfo_several_label_tracks_and_empty():
    raw = json.dumps([[1, [[3.0, 3.0, "V003"]]], [4, [[1.0, 1.0, "V001"]]], [5, []]])
    assert parse_getinfo(raw) == [(1.0, "V001"), (3.0, "V003")]
    assert parse_getinfo("[]") == []


def test_parse_getinfo_strips_text():
    assert parse_getinfo(json.dumps([[0, [[1.0, 1.0, " V001 "]]]])) == [(1.0, "V001")]


# --- takes_from_labels: last good take per line, ends at the next label of any kind

def test_takes_basic_order():
    labels = [(1.0, "V001"), (4.0, "V002"), (9.0, "V003")]
    t, missing = takes_from_labels(labels, IDS, end=12.0)
    assert t == {"V001": (1.0, 4.0), "V002": (4.0, 9.0), "V003": (9.0, 12.0)}
    assert missing == []


def test_takes_retake_keeps_last():
    labels = [(1.0, "V001"), (3.0, "V001"), (6.0, "V002")]
    t, _ = takes_from_labels(labels, IDS[:2], end=8.0)
    assert t["V001"] == (3.0, 6.0)


def test_takes_unsorted_and_unknown_labels_ignored_but_still_end_a_take():
    labels = [(5.0, "note: cough"), (1.0, "V001"), (7.0, "V002")]
    t, _ = takes_from_labels(labels, IDS[:2], end=9.0)
    assert t["V001"] == (1.0, 5.0)  # an unknown label still marks where the take stops
    assert t["V002"] == (7.0, 9.0)


def test_takes_too_short_falls_back_to_previous_take():
    # double press: the last V001 take is 0.1 s long, so the earlier full take is used
    labels = [(1.0, "V001"), (4.0, "V001"), (4.1, "V002")]
    t, _ = takes_from_labels(labels, IDS[:2], end=8.0, min_len=0.4)
    assert t["V001"] == (1.0, 4.0)


def test_takes_missing_lines_reported_in_script_order():
    t, missing = takes_from_labels([(1.0, "V002")], IDS, end=3.0)
    assert list(t) == ["V002"]
    assert missing == ["V001", "V003"]


def test_takes_only_too_short_take_is_missing():
    t, missing = takes_from_labels([(1.0, "V001"), (1.1, "V002")], IDS[:2], end=5.0, min_len=0.4)
    assert "V001" not in t and missing == ["V001"]


def test_takes_no_labels():
    assert takes_from_labels([], IDS, end=5.0) == ({}, IDS)


# --- join_labels: several files -> one timeline, offset by the earlier files' lengths

def test_join_labels_offsets():
    a = [(1.0, "V001")]
    b = [(0.5, "V002"), (2.0, "V003")]
    # each file's end becomes a boundary marker ("|"), so a take never runs into the next file
    assert join_labels([(a, 10.0), (b, 5.0)]) == [(1.0, "V001"), (10.0, "|"), (10.5, "V002"), (12.0, "V003"), (15.0, "|")]


def test_join_labels_file_boundary_ends_a_take():
    # the last take of file 1 must not run into file 2's room tone: a boundary marker ends it
    out = join_labels([([(1.0, "V001")], 10.0), ([(3.0, "V002")], 5.0)])
    t, _ = takes_from_labels(out, IDS[:2], end=15.0)
    assert t["V001"] == (1.0, 10.0)
    assert t["V002"] == (13.0, 15.0)


# --- speech_bounds: trim silence and the keypress click inside a take

def test_speech_bounds_trims_silence():
    a = array.array("h", silence(1.0) + tone(2.0) + silence(1.0))
    s, e = speech_bounds(a, SR, 0.0, 4.0, skip=0.0, pad=0.0)
    assert abs(s - 1.0) < 0.03 and abs(e - 3.0) < 0.03


def test_speech_bounds_skips_key_click():
    # a loud 20 ms click right at the label, then silence, then speech
    a = array.array("h", tone(0.02, 30000) + silence(0.5) + tone(1.0) + silence(0.5))
    s, e = speech_bounds(a, SR, 0.0, 2.02, skip=0.15, pad=0.0)
    assert abs(s - 0.52) < 0.03


def test_speech_bounds_with_room_noise():
    a = array.array("h", silence(1.0, 200) + tone(1.0) + silence(1.0, 200))
    s, e = speech_bounds(a, SR, 0.0, 3.0, skip=0.0, pad=0.0)
    assert abs(s - 1.0) < 0.03 and abs(e - 2.0) < 0.03


def test_speech_bounds_pad_and_clamp():
    a = array.array("h", tone(1.0) + silence(1.0))
    s, e = speech_bounds(a, SR, 0.0, 2.0, skip=0.0, pad=0.1)
    assert s == 0.0 and abs(e - 1.1) < 0.03


def test_speech_bounds_all_silent_returns_none():
    a = array.array("h", silence(2.0))
    assert speech_bounds(a, SR, 0.0, 2.0) is None


# --- label_takes: joined files + audio -> trimmed takes, the way the align step uses it

from vo.labels import label_takes


def test_label_takes_two_files_trimmed_and_retake():
    # file 1 (4 s): V001 read, flubbed, retaken.  file 2 (3 s): V002.
    f1 = silence(0.3) + tone(0.5) + silence(0.7) + silence(0.3) + tone(1.5) + silence(0.7)   # 4.0 s
    f2 = silence(0.5) + tone(2.0) + silence(0.5)                                             # 3.0 s
    a = array.array("h", f1 + f2)
    files = [([(0.0, "V001"), (1.5, "V001")], 4.0), ([(0.2, "V002")], 3.0)]
    takes, missing = label_takes(files, IDS[:2], a, SR, pad=0.0)
    assert missing == []
    s, e = takes["V001"]; assert abs(s - 1.8) < 0.03 and abs(e - 3.3) < 0.03
    s, e = takes["V002"]; assert abs(s - 4.5) < 0.03 and abs(e - 6.5) < 0.03


def test_label_takes_silent_take_is_missing():
    a = array.array("h", silence(3.0))
    takes, missing = label_takes([([(0.0, "V001")], 3.0)], IDS[:1], a, SR)
    assert takes == {} and missing == ["V001"]


# the key press for the NEXT line clicks at the very end of a take: it must not count as speech
def test_click_at_the_end_of_a_take_is_not_speech():
    a = array.array("h", silence(1.0) + tone(1.0) + silence(1.5) + tone(0.05) + silence(0.05))  # quiet tail, then a click
    s, e = speech_bounds(a, SR, 0.0, len(a) / SR, pad=0.0)
    assert abs(s - 1.0) < 0.02 and abs(e - 2.0) < 0.02


def test_speech_right_up_to_the_end_is_still_kept_when_there_is_no_tail():
    a = array.array("h", silence(1.0) + tone(1.0) + silence(0.5))
    s, e = speech_bounds(a, SR, 0.0, len(a) / SR, pad=0.0)
    assert abs(e - 2.0) < 0.02


# --- snap_to_speech: whisper's word times run early, so takes found by text get snapped to the audio's own edges
from vo.labels import snap_to_speech


def line_audio():
    # line A: speech 1.0-2.0, gap, line B: speech 2.6-3.6
    return array.array("h", silence(1.0, 30) + tone(1.0) + silence(0.6, 30) + tone(1.0) + silence(1.0, 30))


WORDS = [("line", 1.0, 1.3), ("a", 1.35, 1.7), ("line", 2.6, 2.9), ("b", 2.95, 3.4)]


def test_late_tail_is_kept_when_whisper_ends_the_word_early():
    (s, e), = snap_to_speech({"V001": (1.0, 1.7)}, WORDS, line_audio(), SR).values()
    assert e >= 1.95 and s <= 1.0


def test_early_head_is_kept_when_whisper_starts_late():
    t = snap_to_speech({"V001": (1.3, 2.0)}, [("line", 1.3, 1.5), ("a", 1.55, 2.0)] + WORDS[2:], line_audio(), SR)
    assert t["V001"][0] <= 1.05


def test_never_reaches_into_the_next_line():
    t = snap_to_speech({"V001": (1.0, 1.7), "V002": (2.6, 3.4)}, WORDS, line_audio(), SR)
    assert t["V001"][1] < 2.55 and t["V002"][0] > 2.05
    assert t["V002"][1] >= 3.55


def test_a_take_is_never_shortened():
    t = snap_to_speech({"V001": (0.9, 2.1)}, WORDS, line_audio(), SR)
    assert t["V001"][0] <= 0.9 and t["V001"][1] >= 2.1


def test_silence_around_the_take_leaves_it_alone():
    quiet = array.array("h", silence(5.0, 30))
    assert snap_to_speech({"V001": (1.0, 1.7)}, WORDS, quiet, SR) == {"V001": (1.0, 1.7)}


def test_back_to_back_takes_never_overlap():
    # whisper sometimes glues the pause between two lines onto a word, so one take ends where the next begins; with a
    # short pause, growing either edge would run straight into the other line
    audio = array.array("h", silence(1.0, 30) + tone(1.0) + silence(0.1, 30) + tone(1.0) + silence(1.0, 30))
    words = [("line", 1.0, 1.3), ("a", 1.35, 1.9), ("line", 1.9, 2.5), ("b", 2.55, 3.0)]
    t = snap_to_speech({"V001": (1.0, 1.9), "V002": (1.9, 3.0)}, words, audio, SR)
    assert t["V001"][1] <= t["V002"][0]
    assert t["V001"][1] <= 1.9 + 1e-9 and t["V002"][0] >= 1.9 - 1e-9
