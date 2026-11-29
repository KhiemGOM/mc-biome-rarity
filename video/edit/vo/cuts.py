"""Turn cuts.csv (line id -> files) and line times into visual segments (file, in point, start, end)."""
import csv, re


LEAD = 0.15   # an anchored shot starts this much before its words, so the picture lands with them


def parse_entries(cell):
    """"a.mp4@12.5~two hundred; b.png" -> [(path, in point, anchor phrase or "")]."""
    out = []
    for part in (cell or "").split(";"):
        part = part.strip()
        if not part:
            continue
        part, _, anchor = part.partition("~")
        path, _, src_in = part.partition("@")
        out.append((path.strip(), float(src_in) if src_in.strip() else 0.0, anchor.strip()))
    return out


def parse_files(cell):
    return [(p, i) for p, i, _ in parse_entries(cell)]


SAME = {"grey": "gray", "colour": "color", "favourite": "favorite", "metres": "meters", "centre": "center"}


def _merge_numbers(words):
    """Whisper writes 215,000 as "215" ",000" and 84,000 as "84" "000": glue the pieces back into one number."""
    out = []
    for w, a, e in words:
        t = w.strip()
        if out and re.fullmatch(r"[,.]?\d{3}[.,!?]?", t) and re.search(r"\d[,.]?$", out[-1][0]):
            pw, pa, _ = out[-1]
            out[-1] = (pw.rstrip(",.") + t.lstrip(",."), pa, e)
        else:
            out.append((t, a, e))
    return out


def _tokens(text):
    from .align import normalize
    return [SAME.get(t, t) for t in normalize(text).split() if t not in ("and", "a")]


def find_phrase(words, phrase):
    """Start time of the first place `phrase` is said in words [(text, start, end)], or None. Compared after
    normalizing (case, punctuation, numbers as words, grey/gray), so "215,000" matches "two hundred and fifteen
    thousand". Falls back to a close match for words whisper glued together ("2b2thack client")."""
    target = _tokens(phrase)
    if not target or not words:
        return None
    toks, starts = [], []
    for w, a, _ in _merge_numbers(words):
        for t in _tokens(w):
            toks.append(t); starts.append(a)
    n = len(target)
    for k in range(len(toks) - n + 1):
        if toks[k:k + n] == target:
            return starts[k]
    from rapidfuzz import fuzz
    goal = " ".join(target)
    for k in range(len(toks)):
        for m in (n, n + 1):
            if k + m <= len(toks) and fuzz.ratio(goal, " ".join(toks[k:k + m])) >= 85:
                return starts[k]
            if k + m <= len(toks) and len(goal) >= 8 and fuzz.partial_ratio(goal, " ".join(toks[k:k + m])) >= 95                     and len(" ".join(toks[k:k + m])) <= len(goal) * 2:
                return starts[k]
    return None


def _anchor_times(s, e, entries, words, owner, notes):
    """Start time of each entry in a slot [s, e): anchored ones at their words (minus LEAD), the rest sharing the time
    between anchors evenly. Anchors not found, or earlier than the previous one, fall back (with a note)."""
    n = len(entries)
    fixed = [None] * n
    fixed[0] = s
    last = s
    for k, (_, _, anchor) in enumerate(entries):
        if not anchor or words is None:
            continue
        t = find_phrase(words, anchor)
        if t is None:
            notes.append(f"{owner}: \"{anchor}\" is not said in this line, shot placed by even split")
            continue
        t = max(s, min(e, t - LEAD))
        if k > 0 and t <= last + 1e-6:
            notes.append(f"{owner}: \"{anchor}\" comes before the shot ahead of it, anchor ignored")
            continue
        fixed[k] = t if k > 0 else s
        last = fixed[k]
    starts = list(fixed)
    k = 0
    while k < n:
        if starts[k] is not None:
            k += 1
            continue
        j = k
        while j < n and starts[j] is None:
            j += 1
        a = starts[k - 1]
        b = starts[j] if j < n else e
        span = j - k + 1
        for m in range(k, j):
            starts[m] = a + (b - a) * (m - k + 1) / span
        k = j
    return starts


def edit_words(words, take, edit_start, pad):
    """Whisper words of one take (source seconds) -> the same words on the edit timeline, where the take's audio was
    placed from `edit_start`, cut from take start - pad."""
    a, b = take
    return [(w, round(edit_start + ws - (a - pad), 3), round(edit_start + we - (a - pad), 3))
            for w, ws, we in words if a - pad <= (ws + we) / 2 <= b + pad]


def load(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["id"]: r["files"] for r in csv.DictReader(f)}


def segments(order, times, cuts, end, keys=False, words=None, notes=None):
    """order: item ids in script order. times: {id: (start, end)} for items that exist in the edit.
    A line with files starts a new visual that holds until the next line with files (or `end`). Several files on a
    line split its slot evenly, unless they name the words they start on (`file~phrase`) and `words` {id: [(text,
    start, end)]} has that line's words on the edit timeline."""
    notes = [] if notes is None else notes
    for k in cuts:
        if k not in order:
            raise KeyError(f"cuts.csv names {k}, which is not in the script")
    starts = [(times[i][0], parse_entries(cuts.get(i, "")), i) for i in order if i in times and parse_entries(cuts.get(i, ""))]
    segs = []
    for n, (s, entries, owner) in enumerate(starts):
        e = starts[n + 1][0] if n + 1 < len(starts) else end
        at = _anchor_times(s, e, entries, (words or {}).get(owner) if words is not None else None, owner, notes)
        for k, (path, src_in, _) in enumerate(entries):
            a, b = at[k], (at[k + 1] if k + 1 < len(entries) else e)
            segs.append(((f"{owner}#{k}",) if keys else ()) + (path, src_in, a, b))
    return segs


def load_overlays(path):
    with open(path, encoding="utf-8", newline="") as f:
        return {r["id"]: r.get("overlay", "") for r in csv.DictReader(f)}


def overlay_segments(order, times, overlays, keys=False, words=None, notes=None):
    """Overlays (lower thirds, notes, gags) show for their own line only, not held. Several on one line take turns,
    splitting the line evenly in the order given (or starting on their words, `file~phrase`), so they never sit on top
    of each other on the overlay track."""
    notes = [] if notes is None else notes
    segs = []
    for i in order:
        if i in times:
            entries = parse_entries(overlays.get(i, ""))
            if not entries:
                continue
            s, e = times[i]
            lw = (words or {}).get(i) if words is not None else None
            if len(entries) == 1 and entries[0][2] and lw is not None:   # a lone anchored overlay starts on its words
                t = find_phrase(lw, entries[0][2])
                if t is None:
                    notes.append(f"{i}: \"{entries[0][2]}\" is not said in this line, overlay shown for the whole line")
                at = [max(s, min(e, t - LEAD)) if t is not None else s]
            else:
                at = _anchor_times(s, e, entries, lw, i, notes)
            for k, (path, src_in, _) in enumerate(entries):
                a, b = at[k], (at[k + 1] if k + 1 < len(entries) else e)
                segs.append(((f"ov:{i}#{k}",) if keys else ()) + (path, src_in, a, b))
    return segs
