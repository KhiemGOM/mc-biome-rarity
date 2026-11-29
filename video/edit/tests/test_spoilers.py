"""No spoiler on screen before the reveal: nothing named SPOILER_ or mushroom under any line before "Mushroom fields."
(VIDEO_SCRIPT.md + cuts.csv, the real project files)."""
import os
from vo.cuts import load, load_overlays, parse_files
from vo.script_lines import parse

EDIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_nothing_spoils_number_one_before_the_reveal():
    its = parse(open(os.path.join(EDIT, "..", "VIDEO_SCRIPT.md"), encoding="utf-8").read())
    reveal = next(k for k, i in enumerate(its) if i.kind == "vo" and i.text.lower().startswith("mushroom fields."))
    cuts, ov = load(os.path.join(EDIT, "cuts.csv")), load_overlays(os.path.join(EDIT, "cuts.csv"))
    bad = []
    for i in its[:reveal]:
        for path, _ in parse_files(cuts.get(i.id, "")) + parse_files(ov.get(i.id, "")):
            name = os.path.basename(path).lower()
            if "spoiler" in name or "mushroom" in name:
                bad.append(f"{i.id}: {path}")
    assert not bad, "spoilers before the reveal: " + ", ".join(bad)


def test_cold_open_shows_no_footage_of_the_countdown_biomes():
    # showing our top 6 three minutes in gives the countdown away (camman's own videos are fine: that's his answer)
    countdown = ("eroded_badlands", "ice_spikes", "peaks", "stony", "windswept_gravelly", "pale_garden", "mangrove")
    its = parse(open(os.path.join(EDIT, "..", "VIDEO_SCRIPT.md"), encoding="utf-8").read())
    cuts = load(os.path.join(EDIT, "cuts.csv"))
    bad = [f"{i.id}: {p}" for i in its if i.section == "0" for p, _ in parse_files(cuts.get(i.id, ""))
           if any(c in os.path.basename(p).lower() for c in countdown)]
    assert not bad, "countdown biomes in the cold open: " + ", ".join(bad)
