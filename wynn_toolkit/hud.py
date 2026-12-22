"""Decode Wynncraft's action bar: real HP, mana, and quest dialogue.

Vanilla health is useless on Wynncraft: player_health() stayed at 20/20 while the real
value fell to 5/101. The real numbers are drawn in the action bar with a private font:

  U+E010..U+E019         digits 0..9
  U+E01F                 "/"
  U+CFFxx and U+D0002    pixel spacing INSIDE a number: drop it
  other U+D00xx          a gap between things

HP comes FIRST (red, left) and mana SECOND (blue, right). Getting this backwards looks
fine until you take damage, because both are usually full.
"""
import re

DIGITS = {chr(0xE010 + i): str(i) for i in range(10)}
DIGITS[chr(0xE01F)] = "/"


def pairs(actionbar):
    """Every "current/maximum" pair in the bar, left to right."""
    out = []
    for c in actionbar or "":
        o = ord(c)
        if 0xE000 <= o <= 0xF8FF:
            out.append(DIGITS.get(c, " "))
        elif 0xCFF00 <= o <= 0xCFFFF or o == 0xD0002:
            continue
        else:
            out.append(" ")
    return [(int(a), int(b)) for a, b in re.findall(r"(\d+)/(\d+)", "".join(out))]


def vitals(actionbar):
    """{"hp", "hp_max", "mana", "mana_max"}, or None when this isn't a normal HUD bar."""
    found = pairs(actionbar)
    if len(found) != 2:
        return None
    (hp, hp_max), (mana, mana_max) = found
    if not (0 <= hp <= hp_max and hp_max > 0 and 0 <= mana <= mana_max and mana_max > 0):
        return None
    return {"hp": hp, "hp_max": hp_max, "mana": mana, "mana_max": mana_max}


def is_dialogue(actionbar):
    """NPC dialogue is in the action bar, not chat. Every page contains "to continue"."""
    return "to continue" in (actionbar or "").lower()
