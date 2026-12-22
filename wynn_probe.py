r"""\wynn_probe [seconds]   Record what the game shows while YOU play (default 30, max 600).

Writes wynn_probe.jsonl next to this file: the raw action bar, sidebar and name tags around
you, twice a second. Use it to check or update docs/FINDINGS.md after a game update, or give
the file to an AI assistant instead of guessing. It only reads.

Left out on purpose: chat, your coordinates, tags near real players and party rows. A name can
still slip through in other text, so look through the file before you share it.
"""
import json
import math
import os
import re
import sys
import time

from wynn_toolkit import reads

import minescript as m

from wynn_toolkit import labels, live

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wynn_probe.jsonl")
PARTY_ROW = re.compile(r"-\s*\[[^\]]*\]")


def sample(bar, distance=16):
    row = {"errors": []}

    def part(name, fn):
        try:
            row[name] = fn()
        except Exception as err:
            row["errors"].append("%s: %s" % (name, str(err)[:160]))

    part("vanilla_health", lambda: reads.read(m.player_health))
    if bar:
        part("actionbar", bar.read)
    part("sidebar", lambda: [s for s in live.sidebar_lines() if s and not PARTY_ROW.match(s)])
    part("tags", lambda: tags(distance))
    return row


def tags(distance):
    me, displays, players = reads.together(
        m.player_position,
        (m.entities, {"max_distance": distance, "nbt": True, "type": "entity.minecraft.text_display"}),
        (m.entities, {"max_distance": distance + 4, "type": "entity.minecraft.player"}))
    people = [labels.get(p, "position") for p in players if labels.real_player(p)]
    out = []
    for d in displays[:60]:
        at = labels.get(d, "position")
        if any(math.hypot(at[0] - p[0], at[2] - p[2]) < 1.5 for p in people):
            continue                         # could be a person's name tag
        out.append({"offset": [round(a - b, 2) for a, b in zip(at, me)],
                    "label": labels.read_label(d), "nbt": (labels.get(d, "nbt") or "")[:3000]})
    return out


def main(args):
    seconds = max(1, min(600, int(args[0]))) if args and args[0].isdigit() else 30
    try:
        bar = live.ActionBar()
    except Exception as err:
        bar = None
        m.echo("[probe] No action bar: %s" % str(err)[:160])
    m.echo("[probe] Recording for %d s. Just play." % seconds)
    rows = problems = 0
    start = time.monotonic()
    with open(FILE, "w", encoding="utf-8") as out:
        while time.monotonic() - start < seconds:
            row = sample(bar)
            row["t"] = round(time.monotonic() - start, 2)
            out.write(json.dumps(row) + "\n")
            out.flush()                      # a crash keeps everything so far
            rows += 1
            problems += bool(row["errors"])
            time.sleep(.5)
    m.echo("[probe] Done: %d samples, %d with problems. Saved to wynn_probe.jsonl" % (rows, problems))


if __name__ == "__main__":
    main(sys.argv[1:])
