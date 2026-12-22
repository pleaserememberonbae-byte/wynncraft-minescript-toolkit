"""Read the tracked quest from the sidebar.

Layout: "Tracked Quest:", the quest name, then the objective wrapped over several lines.
Traps: Wynncraft pads lines with runs of U+00C0 ("\u00c0"), no-break spaces and private-use
glyphs; the live objective may lack the wiki's final full stop; and two sidebar objectives
alternate while it updates, so read the one in the SIDEBAR display slot, not the first.
"""
import re

SPACERS = re.compile("[\u00c0\ue000-\uf8ff\U000f0000-\U0010ffff]+")


def clean(text):
    text = re.sub("\u00a7.", "", str(text or ""))
    return re.sub(r"\s+", " ", SPACERS.sub(" ", text).replace("\u00a0", " ")).strip()


def tracked_quest(lines):
    """{"quest", "objective"} from raw sidebar lines (top to bottom), or None."""
    lines = [clean(s) for s in lines]
    start = next((i for i, s in enumerate(lines) if s.lower().startswith("tracked quest")), None)
    if start is None or start + 1 >= len(lines) or not lines[start + 1]:
        return None
    objective = []
    for s in lines[start + 2:]:
        # A blank line, the next heading, or a party row such as "- [||58||] Name [5]".
        if len(s) <= 1 or s.endswith(":") or re.match(r"-\s*\[[^\]]*\]", s):
            break
        objective.append(s)
    return {"quest": lines[start + 1], "objective": " ".join(objective)}


def coordinates(objective):
    """(x, y, z) when the objective gives them, e.g. "... at [-322, 71, -1565]"."""
    hit = re.search(r"\[(-?\d+),\s*(-?\d+),\s*(-?\d+)\]", objective or "")
    return tuple(map(int, hit.groups())) if hit else None


def same_objective(live, wiki):
    """Compare wording only: punctuation and spacing differ between the game and the wiki."""
    words = lambda s: re.findall(r"[a-z0-9]+", (s or "").lower())
    return words(live) == words(wiki)
