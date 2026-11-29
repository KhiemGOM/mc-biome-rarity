"""Put what you actually said back into VIDEO_SCRIPT.md: after a teleprompter session, each spoken line (V001...)
becomes the whisper transcript of your kept take, so ad-libs and rewordings end up in the script. Line ids don't
change (one script line in, one line out), so cuts, tweaks and the timeline keep pointing at the same lines."""
import re

from .script_lines import SECTION


def spoken_text(words, a, b):
    """The words (text, start, end) whose middle falls inside the take a..b, joined."""
    return " ".join(w for w, s, e in words if a <= (s + e) / 2 <= b).strip()


def _safe(text):
    """A transcript can only replace a line if it still parses as a spoken line."""
    return bool(text) and not text.startswith(("[", "#", "---"))


def rewrite_script(script, new_by_id):
    """-> (new script, ids changed, ids skipped). Walks the script the way script_lines.parse does and swaps the
    text of the spoken lines named in new_by_id. Skipped: empty or unsafe transcripts, ids not in the script."""
    lines = script.splitlines(keepends=True)
    section, n_vo, seen, changed, skipped = None, 0, set(), [], []
    for k, raw in enumerate(lines):
        line = raw.strip()
        if SECTION.match(line):
            section = line
            continue
        if section is None or not line or line == "---" or line.startswith("#") or line.startswith("["):
            continue
        n_vo += 1
        vid = f"V{n_vo:03d}"
        if vid not in new_by_id:
            continue
        seen.add(vid)
        new = re.sub(r"\s+", " ", new_by_id[vid]).strip()
        if not _safe(new):
            skipped.append(vid)
            continue
        if new == line:
            continue
        ending = raw[len(raw.rstrip("\r\n")):]
        lead = raw[:len(raw) - len(raw.lstrip())]
        lines[k] = lead + new + ending
        changed.append(vid)
    skipped += sorted(v for v in new_by_id if v not in seen)
    return "".join(lines), changed, skipped
