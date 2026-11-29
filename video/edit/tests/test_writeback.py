"""Your recorded words go back into VIDEO_SCRIPT.md (you ad-lib, the script follows)."""
from vo.script_lines import parse
from vo.writeback import rewrite_script, spoken_text

SCRIPT = """# Title

Intro text before any section is never a line.

## 0. Cold open

[CLIP: RTu-RkcdXpE 0.00-2.39 "What's the rarest biome in Minecraft?"]

[VISUAL: thumbnail wall]

If you've ever googled that, you've watched camman18.

[VISUAL: the April 2021 short]

2021.

[NOTE: keep this]

Five videos. Four answers.

## 1. What rare means

So what does rare mean?
"""

W = [("If", 1.0, 1.1), ("you", 1.1, 1.2), ("ever", 1.2, 1.4), ("googled", 1.4, 1.8), ("it,", 1.8, 2.0),
     ("you", 2.1, 2.2), ("know", 2.2, 2.4), ("camman.", 2.4, 3.0),
     ("Twenty", 5.0, 5.3), ("twenty-one.", 5.3, 5.9)]


def test_words_inside_the_take_make_the_line():
    assert spoken_text(W, 0.9, 3.1) == "If you ever googled it, you know camman."


def test_word_straddling_the_edge_goes_where_its_middle_is():
    assert spoken_text(W, 1.0, 1.75) == "If you ever googled"   # googled 1.4-1.8: middle 1.6, inside
    assert spoken_text(W, 1.0, 1.55) == "If you ever"          # middle 1.6 is past 1.55


def test_silent_take_gives_nothing():
    assert spoken_text(W, 3.5, 4.5) == ""


def test_changed_line_replaces_only_that_line():
    new, changed, skipped = rewrite_script(SCRIPT, {"V001": "If you ever googled it, you know camman."})
    assert changed == ["V001"] and skipped == []
    assert "If you ever googled it, you know camman.\n" in new
    assert "you've watched camman18" not in new
    assert new.replace("If you ever googled it, you know camman.", "If you've ever googled that, you've watched camman18.") == SCRIPT


def test_cues_notes_header_and_clips_are_untouched():
    new, _, _ = rewrite_script(SCRIPT, {"V001": "a", "V002": "b", "V003": "c", "V004": "d"})
    for keep in ('[CLIP: RTu-RkcdXpE 0.00-2.39 "What\'s the rarest biome in Minecraft?"]', "[VISUAL: thumbnail wall]",
                 "[NOTE: keep this]", "Intro text before any section is never a line.", "## 1. What rare means"):
        assert keep in new
    assert [i.text for i in parse(new) if i.kind == "vo"] == ["a", "b", "c", "d"]


def test_ids_stay_the_same_after_rewriting():
    before = [(i.id, i.kind) for i in parse(SCRIPT)]
    new, _, _ = rewrite_script(SCRIPT, {"V002": "Twenty twenty-one."})
    assert [(i.id, i.kind) for i in parse(new)] == before


def test_same_words_with_different_spacing_is_not_a_change():
    new, changed, _ = rewrite_script(SCRIPT, {"V002": "  2021.  "})
    assert changed == [] and new == SCRIPT


def test_empty_transcript_keeps_the_written_line():
    new, changed, skipped = rewrite_script(SCRIPT, {"V002": ""})
    assert new == SCRIPT and changed == [] and skipped == ["V002"]


def test_transcript_that_would_parse_as_a_cue_or_heading_is_kept_out():
    for bad in ("[beat] okay", "# hello", "---", "## 2. Oops"):
        new, changed, skipped = rewrite_script(SCRIPT, {"V003": bad})
        assert new == SCRIPT and skipped == ["V003"], bad


def test_unknown_id_is_reported_not_written():
    new, changed, skipped = rewrite_script(SCRIPT, {"V099": "hello"})
    assert new == SCRIPT and skipped == ["V099"]


def test_windows_line_endings_survive():
    crlf = SCRIPT.replace("\n", "\r\n")
    new, changed, _ = rewrite_script(crlf, {"V002": "Twenty twenty-one."})
    assert changed == ["V002"] and "Twenty twenty-one.\r\n" in new and "\n" not in new.replace("\r\n", "")


def test_align_step_writes_your_words_into_the_script_file(tmp_path, monkeypatch):
    from vo import run
    script = tmp_path / "VIDEO_SCRIPT.md"
    script.write_bytes(SCRIPT.replace("\n", "\r\n").encode("utf-8"))
    monkeypatch.setattr(run, "SCRIPT", str(script))
    monkeypatch.setattr(run, "EDIT", str(tmp_path))
    monkeypatch.setattr(run, "WORK", str(tmp_path / "work"))
    monkeypatch.setattr(run, "transcribe", lambda wav: W)
    run.write_back("clean.wav", {"V001": (0.9, 3.1), "V002": (4.9, 6.0), "V003": (7.0, 8.0)})  # V003: silence
    text = script.read_bytes().decode("utf-8")
    vo = [i.text for i in parse(text) if i.kind == "vo"]
    assert vo == ["If you ever googled it, you know camman.", "Twenty twenty-one.", "Five videos. Four answers.",
                  "So what does rare mean?"]
    assert "\r\n" in text and "\n" not in text.replace("\r\n", "")
    assert "V001" in (tmp_path / "VO_READ.md").read_text(encoding="utf-8")
