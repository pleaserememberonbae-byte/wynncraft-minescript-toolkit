r"""\wynn_check   Can scripts read Wynncraft on this PC? Takes a few seconds, only reads.

Run it first, and again after a Wynncraft or Minecraft update: it says what broke.
"""
from wynn_toolkit import reads

import minescript as m

from wynn_toolkit import hud, live, sidebar


def speed():
    ms = reads.frame_ms()
    if ms > 25:
        raise RuntimeError("%.0f ms per read is slow. Is this window in the background, or \"Reduce FPS when\" set to AFK?" % ms)
    return "%.0f ms per read" % ms


def vitals():
    bar = live.ActionBar().read()
    v = hud.vitals(bar)
    if not v:
        raise RuntimeError("no HP/mana in the action bar. Join a class, and finish any dialogue first")
    return "HP %(hp)d/%(hp_max)d, mana %(mana)d/%(mana_max)d (compare with your screen)" % v


def quest():
    q = sidebar.tracked_quest(live.sidebar_lines())
    if not q:
        raise RuntimeError("no tracked quest on the sidebar. Track one to test this")
    return "%(quest)s: %(objective)s" % q


def names():
    found = [label for _, label in live.nearby(24) if label["kind"] in ("enemy", "guard", "npc")]
    if not found:
        raise RuntimeError("no labelled mob or NPC within 24 blocks. Stand near one to test this")
    return ", ".join("%s (%s)" % (x["name"], x["kind"]) for x in found[:5])


def main():
    good = 0
    checks = (("Speed", speed), ("HP and mana", vitals), ("Quest", quest), ("Names", names))
    for name, check in checks:
        try:
            m.echo("[check] OK   %s: %s" % (name, check()))
            good += 1
        except Exception as err:
            m.echo("[check] LOOK %s: %s" % (name, str(err)[:200]))
    m.echo("[check] %d of %d OK" % (good, len(checks)))


if __name__ == "__main__":
    main()
