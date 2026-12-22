"""The in-game side: fetch what hud.py, labels.py and sidebar.py need. Never sends input."""
from . import reads                      # first: fixes text encoding

import minescript as m

from . import labels, sidebar

# Private fields of Minecraft's Gui: Fabric 1.21.11 name first, then the Mojang name.
TEXT = ("field_2018", "overlayMessageString")
TIMER = ("field_2041", "overlayMessageTime")


class ActionBar:
    """Minescript has no action bar function, so read the private field through Java.
    The first read can take a few seconds."""

    def __init__(self):
        from java import JavaClass
        self.gui = JavaClass("net.minecraft.client.Minecraft").getInstance().gui
        self.text, self.timer = self._field(TEXT), self._field(TIMER)

    def _field(self, names):
        cls = self.gui.getClass()
        while cls is not None:
            for name in names:
                try:
                    field = cls.getDeclaredField(name)
                except Exception:
                    continue
                field.setAccessible(True)
                return field
            cls = cls.getSuperclass()
        raise LookupError("No field %s. Minecraft's names changed: see docs/FINDINGS.md" % (names,))

    def read(self):
        # The text stays behind after it fades. Only the timer says it is showing.
        if int(str(self.timer.get(self.gui))) <= 0:
            return ""
        message = self.text.get(self.gui)
        return str(message.getString()) if message else ""


def nearby(distance=16):
    """[(body, label)] around you, for bodies with a readable name tag. Real players are
    left out."""
    everything, tags = reads.together(
        (m.entities, {"max_distance": distance}),
        (m.entities, {"max_distance": distance, "type": "entity.minecraft.text_display", "nbt": True}))
    bodies = {labels.get(e, "id"): e for e in everything
              if not labels.get(e, "type", "").endswith("text_display")}
    found = labels.match(list(bodies.values()) + list(tags))
    return [(bodies[i], label) for i, label in found.items() if not labels.real_player(bodies[i])]


def sidebar_lines():
    """Sidebar text, top to bottom."""
    board = reads.read(m.get_scoreboard)
    if board is None:
        return []
    return [sidebar.clean(e.display_name) for e in sorted(board.entries, key=lambda e: -e.score)]
