"""Tell enemies, NPCs and guards apart from their floating name tags.

A Wynncraft name tag is a separate `text_display` entity about 2 blocks above the feet of
the body it belongs to. The body does not carry the name. Pass in entity dicts or objects
with `id`, `type`, `position`, `name` and `nbt` (Minescript's entities(nbt=True) works).

  enemy   exactly one red name + an "LV" badge
  guard   an "LV" badge, but the name isn't red
  npc     an "NPC" badge

Don't use a list of mob names as the test. The wiki's list misses real mobs.
"""
import math
import re

from . import entities as snbt

NOT_BODIES = ("item", "experience", "arrow", "display", "area_effect_cloud", "marker", "armor_stand",
              "firework", "potion", "snowball", "egg", "trident", "falling_block", "lightning",
              "fishing_bobber", "wind_charge", "fireball", "tnt", "painting")


def get(e, key, default=None):
    return e.get(key, default) if isinstance(e, dict) else getattr(e, key, default)


def real_player(e):
    """A person, not an NPC with a player model: real accounts have version-4 UUIDs."""
    uuid = get(e, "uuid", "") or ""
    return get(e, "type", "").endswith(".player") and len(uuid) > 14 and uuid[14] == "4"


def badge(texts):
    """Letters of the coloured pill, U+E030..U+E049 = A..Z. "LV" on fighters, "NPC" on NPCs."""
    return "".join(chr(65 + ord(c) - 0xE030) for t in texts for c in t if 0xE030 <= ord(c) <= 0xE049)


def level(texts):
    """The number in the "LV 12" pill (digits are U+E050..U+E059), or None."""
    joined = re.sub("[\U000cff00-\U000cffff]", "", "".join(texts))
    hit = re.search("\ue03b\ue045\ue061([\ue050-\ue059]+)", joined)
    return int("".join(str(ord(c) - 0xE050) for c in hit[1])) if hit else None


def read_label(display):
    """{"name", "kind", "level", "texts"} for one text_display entity."""
    red, _, _, texts = snbt.components(snbt.compound(get(display, "nbt", "")))
    pill = badge(texts)
    if "NPC" in pill:
        kind = "npc"
    elif "LV" in pill:
        kind = "enemy" if len(red) == 1 else "guard"
    else:
        kind = "other"          # loot chests, damage numbers, XP popups, signs ...
    readable = [re.sub(r"\u00a7.", "", t).replace("\\n", " ").strip() for t in (red or texts)]
    return {"name": next((t for t in readable if re.search("[A-Za-z]", t)), None),
            "kind": kind, "level": level(texts), "texts": texts}


def match(entities):
    """{body id: label} using horizontal distance. Overlapping mobs each get one label."""
    bodies = [e for e in entities if not any(w in get(e, "type", "") for w in NOT_BODIES)]
    result, packs = {}, {}
    for d in entities:
        if not get(d, "type", "").endswith("text_display"):
            continue
        p = get(d, "position")
        near = []
        for i, b in enumerate(bodies):
            q = get(b, "position")
            if .1 < p[1] - q[1] < 4.5:
                near.append((math.hypot(p[0] - q[0], p[2] - q[2]), i))
        near.sort()
        if not near or near[0][0] > .85:
            continue
        tied = [i for dist, i in near if dist - near[0][0] < .12]
        label = read_label(d)
        if len(tied) == 1:
            result.setdefault(get(bodies[tied[0]], "id"), label)
        elif label["kind"] == "enemy":
            packs.setdefault(frozenset(tied), []).append(label)
    # Mobs in a pack stand inside each other: a quarter of recorded enemy labels were tied.
    # Share them out only if there is one enemy label per body, so no friendly can be hit.
    for tied, labels in packs.items():
        ids = [get(bodies[i], "id") for i in sorted(tied)]
        if len(labels) == len(ids) and not any(i in result for i in ids):
            result.update(zip(ids, labels))
    return result
