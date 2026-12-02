"""Teleprompter that drives Audacity. Run from video/edit with Audacity open (mod-script-pipe enabled):

  .venv\\Scripts\\python -m vo.prompter [name] [--from V030]

Keys: S start/stop recording | Space, Right or Enter: next line | R: retake this line | P: listen back to your last
take of this line (stops recording first) | Left or Backspace: previous line | Up/Down: text size | Esc: stop and quit.

While recording, every line that comes up drops an Audacity label with its id (V001...). On stop, the project is
exported to rec/<name>.wav (or you export it with Ctrl+Shift+E if Audacity's scripted export fails) and the labels
to rec/<name>.labels.json, which the align step uses instead of guessing.
Without Audacity it still works as a plain teleprompter."""
import json, os, sys, time
from .labels import parse_getinfo, takes_from_labels

EDIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REC = os.path.join(EDIT, "rec")


class AudacityPipe:
    """Audacity's mod-script-pipe (Windows named pipes)."""
    TO, FROM, EOL = r"\\.\pipe\ToSrvPipe", r"\\.\pipe\FromSrvPipe", "\r\n\0"

    def __init__(self):
        self.to = open(self.TO, "w")
        self.fr = open(self.FROM, "r")

    def do(self, command):
        self.to.write(command + self.EOL); self.to.flush()
        out = []
        while True:
            line = self.fr.readline()
            if line == "":
                raise OSError("Audacity closed the pipe")
            if line == "\n" and out and out[-1].startswith("BatchCommand finished"):
                break
            out.append(line.rstrip("\n"))
        if out and "Failed" in out[-1]:
            raise OSError(f"Audacity: {command} -> {' '.join(out)[:200]}")
        return "\n".join(out[:-1])

    def record(self):  # always at the end of the project, never on top of an earlier take (e.g. after listening back)
        self.do("SelectNone:"); self.do("CursProjectEnd:"); self.do("Record1stChoice:")

    def play(self, a, b):
        self.do("Stop:"); self.do(f"SelectTime: Start={a:.3f} End={b:.3f}"); self.do("Play:")
    def stop(self): self.do("Stop:")
    def labels(self): return parse_getinfo(self.do("GetInfo: Type=Labels Format=JSON"))
    def label_count(self): return len(self.labels())

    def mark(self):  # empty label at the record position (SetLabel during recording would stop it)
        self.do("AddLabelPlaying:")

    def set_label(self, index, text):
        self.do(f'SetLabel: Label={index} Text="{text}"')

    def export(self, path):
        self.do("SelectAll:")
        self.do(f'Export2: Filename="{path}" NumChannels=1')


def _strip_tag(s):
    for tag in ("VISUAL:", "GAG:"):
        if s.startswith(tag):
            return s[len(tag):].strip()
    return s.strip()


def line_context(items):
    """{line id: {"before", "after": camman's quotes right before / right after the line, "visual": what's on screen
    (a silent card just before counts, marked "(card)"), "gags": [GAG]s}} from the parsed script."""
    out, pending_clips, pending_cards, last = {}, [], [], None
    for it in items:
        if it.kind == "clip":
            pending_clips.append(it.text)
            if last:
                out[last]["after"].append(it.text)
        elif it.kind == "card":
            pending_cards += ["(card) " + _strip_tag(v) for v in it.visuals]
        elif it.kind == "vo":
            out[it.id] = {"before": pending_clips, "after": [], "gags": [_strip_tag(g) for g in it.gags],
                          "visual": pending_cards + [_strip_tag(v) for v in it.visuals]}
            pending_clips, pending_cards, last = [], [], it.id
    return out


class Session:
    """What the keys do, independent of the window (tested with a fake client)."""

    def __init__(self, ids, client, start=0, out=None):
        self.ids, self.client, self.idx = list(ids), client, start
        self.out = out or os.path.join(REC, time.strftime("part_%H%M%S"))
        self.recording, self.n, self.marked, self.saved = False, 0, [], []
        self.status = "Ready. S to record." if client else "No Audacity connection: teleprompter only (enable mod-script-pipe)."

    def line(self):
        return self.ids[self.idx]

    def _call(self, fn, *a):
        if not self.client:
            return None
        try:
            return fn(*a)
        except Exception as e:  # Audacity closed or refused: keep the teleprompter alive
            self.client, self.recording = None, False
            self.status = f"Lost the Audacity connection ({str(e)[:80]}). Teleprompter only."
            return None

    def _label(self):
        if self.recording and self.client:
            self._call(self.client.mark)
            if self.client:  # still connected, so the label went in
                self.marked.append(self.line())

    def toggle_record(self):
        if not self.client:
            self.status = "No Audacity connection: can't record from here. Teleprompter only."
            return
        if not self.recording:
            n = self._call(self.client.label_count)
            if not self.client:
                return
            self.n, self.marked = n or 0, []
            self._call(self.client.record)
            if not self.client:
                return
            self.recording, self.status = True, "Recording"
            self._label()
            return
        self._call(self.client.stop)
        self.recording = False
        labels = self._call(self.client.labels)
        if not self.client:
            return
        new = (labels or [])[self.n:]  # this recording's labels, in time order
        pairs = [(t, i) for (t, _), i in zip(new, self.marked)]
        for k, (_, i) in enumerate(pairs):
            self._call(self.client.set_label, self.n + k, i)
        os.makedirs(os.path.dirname(self.out) or ".", exist_ok=True)
        try:  # Audacity 3.7's scripted export fails on some setups: then the WAV is one manual export
            self.client.export(self.out + ".wav"); exported = True
        except OSError:
            exported = False
        self.saved += pairs  # the export holds the whole project, so keep earlier recordings' labels too
        json.dump({"labels": self.saved}, open(self.out + ".labels.json", "w"), indent=1)
        name = os.path.basename(self.out)
        if exported:
            self.status = f"Saved {name}.wav + {len(pairs)} labels. S to record more."
        else:
            self.status = (f"Saved {len(pairs)} labels. Now in Audacity: Ctrl+Shift+E, export the whole project as "
                           f"rec\\{name}.wav (don't trim anything first). S to record more.")
        if len(new) != len(self.marked):
            self.status += f" Label mismatch: Audacity has {len(new)}, expected {len(self.marked)}."

    def _moved(self):
        self._label()
        if self.recording:
            self.status = "Recording"

    def next(self):
        if self.idx < len(self.ids) - 1:
            self.idx += 1
            self._moved()

    def retake(self):
        """Keeps recording: the flubbed audio stays in the file and the align step keeps only the last take."""
        if not self.recording:
            if self.client:
                self.status = "Not recording: R only works while recording (press S first)."
            return
        self._label()
        if self.client:
            n = self.marked.count(self.line())
            self.status = f"Retake {n} of {self.line()}: read it again (the old take gets cut later)"

    def listen(self):
        """Play back the newest take of the line on screen, from its label to the next one (what the edit will use)."""
        if not self.client:
            self.status = "No Audacity connection: nothing to play back."
            return
        if self.recording:
            self.toggle_record()
            if not self.client:
                return
        line = self.line()
        end = max((t for t, _ in self.saved), default=0.0) + 600  # last take: Audacity stops where the audio ends
        takes, _ = takes_from_labels(self.saved, [line], end=end)
        if line not in takes:
            self.status = f"No take of {line} yet in this session. S to record it."
            return
        a, b = takes[line]
        self._call(self.client.play, a, b)
        if self.client:
            self.status = f"Playing your take of {line}. P to hear it again, S to record it again, Space to move on."

    def back(self):
        if self.idx > 0:
            self.idx -= 1
            self._moved()


def main():
    import tkinter as tk
    from .run import items
    a = sys.argv[1:]
    start_id = a[a.index("--from") + 1] if "--from" in a else None
    names = [x for i, x in enumerate(a) if not x.startswith("--") and (i == 0 or a[i - 1] != "--from")]
    every = items()
    vo = [i for i in every if i.kind == "vo"]
    by = {i.id: i for i in vo}
    context = line_context(every)
    try:
        client = AudacityPipe()
    except OSError:
        client = None
    out = os.path.join(REC, names[0]) if names else None
    s = Session([i.id for i in vo], client, start=[i.id for i in vo].index(start_id) if start_id else 0, out=out)

    BG, FG, DIM, RED, MUT, CUE = "#0E1116", "#F2F4F8", "#5B6575", "#FF5A5A", "#97A3B6", "#FFD166"
    root = tk.Tk(); root.title("Teleprompter"); root.configure(bg=BG); root.geometry("1400x800")
    size = [44]
    top = tk.Label(root, bg=BG, fg=MUT, font=("Segoe UI", 16), anchor="w"); top.pack(fill="x", padx=40, pady=(20, 0))
    ctx = tk.Label(root, bg=BG, fg=MUT, justify="left", anchor="nw", font=("Segoe UI", 15)); ctx.pack(fill="x", padx=60, pady=(14, 0))
    cur = tk.Label(root, bg=BG, fg=FG, justify="left", anchor="nw"); cur.pack(fill="both", expand=True, padx=60, pady=(10, 10))
    aft = tk.Label(root, bg=BG, fg=CUE, justify="left", anchor="nw", font=("Segoe UI", 15)); aft.pack(fill="x", padx=60, pady=(0, 10))
    nxt = tk.Label(root, bg=BG, fg=DIM, justify="left", anchor="nw"); nxt.pack(fill="x", padx=60)
    bot = tk.Label(root, bg=BG, fg=DIM, font=("Segoe UI", 12), anchor="w",
                   text="S record/stop   Space/Right next   R retake   P listen back   Left back   Up/Down size   Esc quit")
    bot.pack(fill="x", padx=40, pady=(10, 20))

    def draw(*_):
        it = by[s.line()]
        w = max(400, root.winfo_width() - 140)
        rec = "  ● REC" if s.recording else ""
        top.config(text=f"{it.section}   {it.id}  ({s.idx + 1}/{len(s.ids)}){rec}     {s.status}", fg=RED if s.recording else MUT)
        c = context.get(it.id, {})
        lines = [f'camman just said: "{q}"' for q in c.get("before", [])]
        lines += [f"on screen: {v}" for v in c.get("visual", [])] + [f"gag: {g}" for g in c.get("gags", [])]
        ctx.config(text="\n".join(lines), wraplength=w)
        cur.config(text=it.text + ("\n\n(pause)" if it.pause_after else ""), font=("Segoe UI", size[0]), wraplength=w)
        aft.config(text="\n".join(f'then camman: "{q}"  (pause for it)' for q in c.get("after", [])), wraplength=w)
        n = by[s.ids[s.idx + 1]].text if s.idx + 1 < len(s.ids) else "(end)"
        nxt.config(text=n, font=("Segoe UI", max(14, size[0] // 2)), wraplength=w)

    def key(fn):
        return lambda e: (fn(), draw())

    for k in ("<space>", "<Right>", "<Return>"):
        root.bind(k, key(s.next))
    for k in ("<Left>", "<BackSpace>"):
        root.bind(k, key(s.back))
    root.bind("r", key(s.retake)); root.bind("s", key(s.toggle_record)); root.bind("p", key(s.listen))
    root.bind("<Up>", lambda e: (size.__setitem__(0, size[0] + 4), draw()))
    root.bind("<Down>", lambda e: (size.__setitem__(0, max(16, size[0] - 4)), draw()))

    def quit_(e=None):
        if s.recording:
            s.toggle_record()
        root.destroy()
    root.bind("<Escape>", quit_); root.protocol("WM_DELETE_WINDOW", quit_)
    root.bind("<Configure>", draw)
    draw(); root.mainloop()


if __name__ == "__main__":
    main()
