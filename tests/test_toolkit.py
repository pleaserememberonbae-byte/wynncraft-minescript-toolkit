"""python -m unittest discover -s tests"""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from wynn_toolkit import hud, labels, nav, sidebar


def pill(letters, digits=""):
    s = "\U000cffff".join(chr(0xE030 + ord(c) - 65) for c in letters)
    if digits:
        s += "\U000cffff\ue061\U000cffff" + "\U000cffff".join(chr(0xE050 + int(c)) for c in digits)
    return "\ue060\U000cffff" + s + "\U000cffff\ue062"


def tag(eid, pos, name, color, badge):
    return {"id": eid, "type": "entity.minecraft.text_display", "position": [pos[0], pos[1] + 2.01, pos[2]],
            "nbt": '{text:{extra:[{color:"%s",text:"%s"},{color:"white",text:"%s"}],text:""}}' % (color, name, badge)}


def body(eid, pos, kind="zombie"):
    return {"id": eid, "type": "entity.minecraft." + kind, "position": list(pos)}


class Hud(unittest.TestCase):
    def test_real_action_bars(self):
        samples = json.loads((HERE / "glyph_samples.json").read_text(encoding="utf8"))
        self.assertGreaterEqual(len(samples), 3)
        for key, bar in samples.items():
            (hp, hp_max), (mana, mana_max) = json.loads(key)
            self.assertEqual(hud.vitals(bar), dict(hp=hp, hp_max=hp_max, mana=mana, mana_max=mana_max))

    def test_other_text(self):
        self.assertIsNone(hud.vitals("HP 5/10"))
        self.assertIsNone(hud.vitals(None))
        self.assertTrue(hud.is_dialogue("Press SHIFT to continue"))


class Labels(unittest.TestCase):
    def test_kinds(self):
        for name, color, badge, kind, lv in (("Shroombones", "red", pill("LV", "3"), "enemy", 3),
                                             ("Ragni Guard Golem", "white", pill("LV", "10"), "guard", 10),
                                             ("Therck", "green", pill("NPC"), "npc", None),
                                             ("Loot Chest", "yellow", "", "other", None)):
            got = labels.match([body(1, (0, 64, 0)), tag(2, (0, 64, 0), name, color, badge)])[1]
            self.assertEqual((got["name"], got["kind"], got["level"]), (name, kind, lv))

    def test_overlapping_pack(self):
        a, b = body(1, (0, 64, 0)), body(2, (.05, 64, 0))
        one, two = (tag(i, (0, 64, 0), "Zombie", "red", pill("LV", "5")) for i in (11, 12))
        self.assertEqual(set(labels.match([a, b, one, two])), {1, 2})
        self.assertEqual(labels.match([a, b, one]), {})       # can't tell which body it is

    def test_far_label_is_ignored(self):
        self.assertEqual(labels.match([body(1, (3, 64, 0)), tag(2, (0, 64, 0), "Zombie", "red", pill("LV", "5"))]), {})


class Sidebar(unittest.TestCase):
    LINES = ["\u00c0\u00c0", "\u00a76Tracked Quest:", "Infested Plants", "Follow Ope to the cave at",
             "[-322, 71, -1565]. \u00c0\u00c0\u00c0", "- [||58||] SomePlayer [5]"]

    def test_tracked(self):
        got = sidebar.tracked_quest(self.LINES)
        self.assertEqual(got, {"quest": "Infested Plants", "objective": "Follow Ope to the cave at [-322, 71, -1565]."})
        self.assertEqual(sidebar.coordinates(got["objective"]), (-322, 71, -1565))
        self.assertTrue(sidebar.same_objective(got["objective"], got["objective"].rstrip(".")))
        self.assertIsNone(sidebar.tracked_quest(["Wynncraft"]))


class Paths(unittest.TestCase):
    def test_walks_round_a_wall(self):
        def blocks(cells):
            return ["minecraft:stone" if y < 64 or (z == 5 and -3 <= x <= 3 and y < 68) else "minecraft:air"
                    for x, y, z in cells]
        path = nav.Nav(nav.World(blocks)).path((0, 64, 0), (.5, 64, 10.5), 1.0)
        self.assertFalse(path["partial"])
        self.assertFalse(any(z == 5 and -3 <= x <= 3 for x, _, z in path["cells"]))


if __name__ == "__main__":
    unittest.main()
