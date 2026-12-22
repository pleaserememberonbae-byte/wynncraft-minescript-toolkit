"""reads.py, live.py, the checker and the probe against a fake Minescript."""
import json
import re
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE)]
from test_toolkit import Sidebar, body, tag, pill

BAR = next(iter(json.loads((HERE / "glyph_samples.json").read_text(encoding="utf8")).values()))
lane = threading.local()
WORLD = {"screen_fast": None, "screen": None, "timer": 40, "said": [], "hang": False}


class Fn:
    def __init__(self, name, fn):
        self.name, self.fn = name, fn

    def as_async(self, **kwargs):
        value = self.fn(**kwargs)

        def wait(timeout=None):
            if WORLD["hang"]:
                raise TimeoutError(self.name)
            return value
        return types.SimpleNamespace(wait=wait)

    def __call__(self, *a, **k):
        return self.fn(*a, **k)


class Loop:
    def __enter__(self): lane.fast = True
    def __exit__(self, *a): lane.fast = False


SCENE = [body(1, (0, 64, 3)), tag(2, (0, 64, 3), "Zombie", "red", pill("LV", "5")),
         dict(body(3, (4, 64, 0), "player"), name="SomePlayer", uuid="12345678-1234-4abc-8abc-123456789abc"),
         tag(4, (4, 64, 0), "SomePlayer", "white", pill("LV", "9"))]


def entities(type=None, max_distance=None, nbt=False):
    return [e for e in SCENE if type is None or re.fullmatch(type, e["type"])]


fake = types.ModuleType("minescript")
fake.script_loop = Loop()
fake.echo = WORLD["said"].append
fake.entities = Fn("entities", entities)
fake.player_position = Fn("player_position", lambda: [0., 64., 0.])
fake.player_health = Fn("player_health", lambda: 20.)
fake.screen_name = Fn("screen_name", lambda: WORLD["screen_fast" if getattr(lane, "fast", False) else "screen"])
fake.get_scoreboard = Fn("get_scoreboard", lambda: types.SimpleNamespace(entries=[
    types.SimpleNamespace(score=-i, display_name=s) for i, s in enumerate(Sidebar.LINES)]))


class Field:
    def __init__(self, value): self.value = value
    def setAccessible(self, on): pass
    def get(self, obj): return self.value()


class Cls:
    fields = {"field_2018": Field(lambda: types.SimpleNamespace(getString=lambda: BAR)),
              "field_2041": Field(lambda: WORLD["timer"])}
    def getDeclaredField(self, name): return self.fields[name]
    def getSuperclass(self): return None


java = types.ModuleType("java")
java.JavaClass = lambda name: types.SimpleNamespace(getInstance=lambda: types.SimpleNamespace(
    gui=types.SimpleNamespace(getClass=Cls)))
sys.modules.update(minescript=fake, java=java)
import wynn_check
import wynn_probe
from wynn_toolkit import hud, live, reads


class Live(unittest.TestCase):
    def setUp(self):
        WORLD.update(screen_fast=None, screen=None, timer=40, hang=False)
        WORLD["said"].clear()

    def test_action_bar(self):
        self.assertTrue(hud.vitals(live.ActionBar().read()))
        WORLD["timer"] = 0
        self.assertEqual(live.ActionBar().read(), "")

    def test_nearby(self):
        self.assertEqual([(b["id"], x["name"]) for b, x in live.nearby()], [(1, "Zombie")])

    def test_screen(self):
        self.assertFalse(reads.screen_open())
        WORLD.update(screen_fast="Chat", screen=None)      # a menu that just closed
        self.assertFalse(reads.screen_open())
        WORLD.update(screen="Chat")
        self.assertTrue(reads.screen_open())

    def test_deadline(self):
        WORLD["hang"] = True
        with self.assertRaises(TimeoutError):
            reads.read(fake.player_position)

    def test_cached(self):
        calls = []
        name = reads.Cached(lambda: calls.append(1) or "me", float("inf"))
        self.assertEqual([name(), name(), len(calls)], ["me", "me", 1])

    def test_check(self):
        wynn_check.main()
        self.assertIn("4 of 4 OK", WORLD["said"][-1])
        WORLD["hang"] = True
        wynn_check.main()                                  # reports, never crashes
        self.assertIn("1 of 4 OK", WORLD["said"][-1])

    def test_probe_leaves_people_out(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "p.jsonl"
            with patch.object(wynn_probe, "FILE", str(file)):
                wynn_probe.main(["1"])
            text = file.read_text(encoding="utf8")
        row = json.loads(text.splitlines()[0])
        self.assertFalse(row["errors"])
        self.assertEqual(row["tags"][0]["label"]["name"], "Zombie")
        self.assertTrue(hud.vitals(row["actionbar"]))
        self.assertNotIn("SomePlayer", text)


if __name__ == "__main__":
    unittest.main()
