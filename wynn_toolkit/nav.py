r"""Terrain-aware A* path finding over Minecraft blocks, from any block reader.

  World  block states read 8x8x8 at a time through getblocklist, kept ~20 s
  Nav    A* from your feet cell to "near the goal", 8 directions. Moves:
           walk   same level, or a step of up to 0.6 (slabs, stairs, paths)
           jump   up to 1.25 higher (needs head room to jump)
           drop   down up to 3 blocks freely; 3-5 only along the trail marked
                  with set_trail (someone walked it, so it's survivable); never more
         Diagonals never cut a wall corner. Lava, fire, magma, cactus, berry
         bushes, cobwebs and powder snow are never stood in. Water is allowed but
         costs more; cells next to a big drop cost more (stays off ledges).
Pure Python apart from the getblocklist call it is given, so it can be tested offline.
"""
import heapq
import math
import time

AIR_WORDS = ("air", "short_grass", "tall_grass", "fern", "flower", "sapling", "torch", "sign",
             "banner", "button", "lever", "rail", "tripwire", "pressure_plate", "redstone_wire",
             "vine", "ladder", "sugar_cane", "dead_bush", "wheat", "carrots", "potatoes", "beetroots",
             "light", "dandelion", "poppy", "tulip", "orchid", "allium", "bluet", "daisy", "cornflower",
             "lily_of", "rose_bush", "lilac", "peony", "sunflower", "pitcher", "spore_blossom",
             "hanging_roots", "glow_lichen", "structure_void", "nether_sprouts", "roots", "bush",
             "petals", "leaf_litter", "scaffolding", "string", "head", "skull", "flower_pot", "candle",
             "end_rod", "chain", "lantern", "frogspawn", "moss_carpet")
DANGER_WORDS = ("lava", "fire", "magma", "cactus", "sweet_berry", "powder_snow", "cobweb",
                "campfire", "wither_rose", "pointed_dripstone")
TALL_WORDS = ("fence", "_wall", "_bars", "_pane", "bamboo")    # can't stand on / walk through
WATER_WORDS = ("water", "bubble_column", "kelp", "seagrass")
SOLID_LOW = {"farmland": 0.9375, "dirt_path": 0.9375, "chest": 0.875, "trapped_chest": 0.875,
             "ender_chest": 0.875, "enchanting_table": 0.75, "daylight_detector": 0.375,
             "stonecutter": 0.5625, "bed": 0.5625, "cake": 0.5, "lectern": 0.9, "composter": 0.9,
             "soul_sand": 0.875, "mud": 0.875, "honey_block": 0.9375}


def parse(state):
    state = state or "minecraft:air"
    name, _, rest = state.partition("[")
    name = name.replace("minecraft:", "")
    props = {}
    if rest:
        for kv in rest.rstrip("]").split(","):
            k, _, v = kv.partition("=")
            props[k] = v
    return name, props


def classify(state):
    """(kind, height): kind is air / water / low / solid / tall / danger / unknown;
    height is how high a 'low' block's top is inside its cell."""
    name, p = parse(state)
    if name == "void_air":
        return "unknown", 0.0
    if any(w in name for w in DANGER_WORDS):
        return "danger", 1.0
    if name.endswith("_door"):
        return ("air", 0.0) if p.get("open") == "true" else ("tall", 2.0)
    if name.endswith("fence_gate"):
        return ("air", 0.0) if p.get("open") == "true" else ("tall", 1.5)
    if name.endswith("_trapdoor"):
        if p.get("open") == "true":
            return "air", 0.0
        return ("low", 0.1875) if p.get("half") == "bottom" else ("solid", 1.0)
    if name.endswith("_slab"):
        t = p.get("type", "bottom")
        return ("low", 0.5) if t == "bottom" else ("solid", 1.0)
    if name.endswith("_stairs"):
        return ("low", 0.5) if p.get("half", "bottom") == "bottom" else ("solid", 1.0)
    if name.endswith("carpet"):
        return "low", 0.0625
    if name == "snow":
        return "low", 0.125 * int(p.get("layers", "1") or 1)
    if any(w in name for w in WATER_WORDS) or p.get("waterlogged") == "true" and \
            any(w in name for w in AIR_WORDS):
        return "water", 0.0
    if name in SOLID_LOW or name.endswith("_bed"):
        return "low", SOLID_LOW.get(name, 0.5625)
    if any(w in name for w in TALL_WORDS) and "mushroom" not in name:
        return "tall", 1.5
    if name.endswith("mushroom") or name.endswith("fungus"):
        return "air", 0.0
    if any(w in name for w in AIR_WORDS) and not name.endswith("_block") and name != "grass_block":
        return "air", 0.0
    return "solid", 1.0


class World:
    """Block cache: 8x8x8 chunks read with one getblocklist call, re-read after `ttl` s."""

    def __init__(self, getlist, ttl=20.0):
        self.getlist, self.ttl = getlist, ttl
        self.chunks = {}          # chunk key -> (time, {cell: (kind, h)})
        self.reads = 0

    def info(self, c):
        key = (c[0] >> 3, c[1] >> 3, c[2] >> 3)
        ch = self.chunks.get(key)
        now = time.time()
        if ch is None or now - ch[0] > self.ttl:
            bx, by, bz = key[0] * 8, key[1] * 8, key[2] * 8
            cells = [(bx + i, by + j, bz + k) for i in range(8) for j in range(8) for k in range(8)]
            try:
                got = self.getlist([list(q) for q in cells])
            except Exception:
                got = None
            self.reads += 1
            if not got or len(got) != len(cells):
                got = ["minecraft:void_air"] * len(cells)
            ch = (now, {q: classify(s) for q, s in zip(cells, got)})
            self.chunks[key] = ch
            if len(self.chunks) > 3000:
                for k in sorted(self.chunks, key=lambda k: self.chunks[k][0])[:1000]:
                    del self.chunks[k]
        return ch[1][c]


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
FREE_DROP = 3.2      # no fall damage up to 3 blocks
TRAIL_DROP = 5.2     # bigger drops only where the person you follow went


class Nav:
    def __init__(self, world):
        self.w = world
        self.trail = set()                 # feet cells (and neighbours) the person walked
        self._stand = {}
        self._edge = {}
        self.last_nodes = 0

    def reset_cache(self):
        self._stand.clear()
        self._edge.clear()

    def head_ok(self, c):
        return self.w.info(c)[0] in ("air", "water")

    def stand(self, c):
        """Height your feet are at when standing in feet cell c, or None."""
        if c in self._stand:
            return self._stand[c]
        k, h = self.w.info(c)
        out = None
        if k == "low":
            if self.head_ok((c[0], c[1] + 1, c[2])) and (h <= 0.2 or self.head_ok((c[0], c[1] + 2, c[2]))):
                out = c[1] + h
        elif k in ("air", "water"):
            bk, bh = self.w.info((c[0], c[1] - 1, c[2]))
            if self.head_ok((c[0], c[1] + 1, c[2])):
                if bk == "solid" or (bk == "low" and bh > 0.8):
                    out = c[1] - (1.0 - (bh if bk == "low" else 1.0))
                elif k == "water" or bk == "water":
                    out = float(c[1])          # swimming
        self._stand[c] = out
        return out

    def body_clear(self, c):
        return self.w.info(c)[0] in ("air", "water") and self.head_ok((c[0], c[1] + 1, c[2]))

    def drop_below(self, x, y, z, limit=4):
        """How far you'd fall walking into column (x, z) at feet level y (None: further / unsafe)."""
        for d in range(0, limit + 1):
            s = self.stand((x, y - d, z))
            if s is not None:
                return y - s
            if self.w.info((x, y - d, z))[0] not in ("air", "water"):
                return None
        return None

    def edge(self, c):
        """A drop of more than 3 blocks right beside this cell?"""
        if c in self._edge:
            return self._edge[c]
        out = False
        for dx, dz in DIRS[:4]:
            n = (c[0] + dx, c[1], c[2] + dz)
            if self.body_clear(n) and self.stand(n) is None:
                d = self.drop_below(n[0], n[1], n[2], 3)
                if d is None:
                    out = True
                    break
        self._edge[c] = out
        return out

    def moves(self, f, hf):
        out = []
        for dx, dz in DIRS:
            diag = dx and dz
            x, z = f[0] + dx, f[2] + dz
            if diag:   # no cutting corners: both side cells need room for the body
                if not (self.body_clear((f[0] + dx, f[1], f[2])) and self.body_clear((f[0], f[1], f[2] + dz))):
                    continue
            base = 1.414 if diag else 1.0
            # same level or a small step (slab / stair / path block)
            s = (x, f[1], z)
            hs = self.stand(s)
            if hs is not None:
                dh = hs - hf
                if dh <= 0.6:
                    out.append((s, hs, base + (0.15 if dh > 0.1 else 0.0), "walk"))
                    continue
                if dh <= 1.25 and self.head_ok((f[0], f[1] + 2, f[2])):
                    out.append((s, hs, base + 1.0, "jump"))
                continue
            # one up
            u = (x, f[1] + 1, z)
            hu = self.stand(u)
            if hu is not None:
                if hu - hf <= 1.25 and self.head_ok((f[0], f[1] + 2, f[2])) and \
                        (not diag or (self.head_ok((f[0] + dx, f[1] + 2, f[2])) and self.head_ok((f[0], f[1] + 2, f[2] + dz)))):
                    out.append((u, hu, base + (1.0 if hu - hf > 0.6 else 0.2), "jump" if hu - hf > 0.6 else "walk"))
                continue
            # walk off and drop
            if not self.body_clear(s):
                continue
            for d in range(1, 6):
                c = (x, f[1] - d, z)
                hc = self.stand(c)
                if hc is not None:
                    fall = hf - hc
                    if fall <= FREE_DROP:
                        out.append((c, hc, base + 0.4 * fall, "drop"))
                    elif fall <= TRAIL_DROP and c in self.trail:
                        out.append((c, hc, base + 4.0 + 1.5 * fall, "drop"))
                    break
                if self.w.info(c)[0] not in ("air", "water"):
                    break
        return out

    def feet_cell(self, pos):
        """Feet cell for a position (on a slab you're inside the slab's cell)."""
        x, y, z = math.floor(pos[0]), math.floor(pos[1] + 0.02), math.floor(pos[2])
        for dy in (0, -1, 1, -2):
            c = (x, y + dy, z)
            if self.stand(c) is not None:
                return c
        return (x, y, z)

    def path(self, start, goal, goal_r, max_nodes=5000, box=48):
        """Cells from start toward goal (a position), ending within goal_r of it. If it can't
        get there it returns the path to the closest reachable cell (partial=True)."""
        hs = self.stand(start)
        if hs is None:
            hs = float(start[1])
        gx, gy, gz = goal

        def dist(c):
            return math.hypot(c[0] + 0.5 - gx, c[2] + 0.5 - gz)

        def h(c):
            return max(0.0, dist(c) - goal_r) + 0.5 * abs(c[1] - gy) * 0.5

        heap = [(h(start), 0.0, start, hs)]
        best = {start: 0.0}
        prev = {}
        close_c, close_d = start, dist(start)
        n = 0
        found = None
        while heap and n < max_nodes:
            _f, g, c, hc = heapq.heappop(heap)
            if g > best.get(c, 1e18):
                continue
            n += 1
            dc = dist(c)
            if dc < close_d:
                close_c, close_d = c, dc
            if dc <= goal_r and abs(c[1] - gy) <= 2.5:
                found = c
                break
            for to, ht, cost, kind in self.moves(c, hc):
                if abs(to[0] - start[0]) > box or abs(to[2] - start[2]) > box:
                    continue
                if self.w.info(to)[0] == "water":
                    cost += 1.5
                if self.edge(to):
                    cost += 0.8
                if to in self.trail:
                    cost *= 0.8
                ng = g + cost
                if ng < best.get(to, 1e18):
                    best[to] = ng
                    prev[to] = (c, kind)
                    heapq.heappush(heap, (ng + h(to), ng, to, ht))
        self.last_nodes = n
        end = found or close_c
        cells, kinds = [end], []
        while cells[-1] in prev:
            pc, kind = prev[cells[-1]]
            kinds.append(kind)
            cells.append(pc)
        cells.reverse()
        kinds.reverse()
        return {"cells": cells, "kinds": kinds, "partial": found is None, "nodes": n}

    def set_trail(self, crumbs):
        t = set()
        for p in crumbs:
            c = self.feet_cell(p)
            for dx in (-1, 0, 1):
                for dz in (-1, 0, 1):
                    t.add((c[0] + dx, c[1], c[2] + dz))
        self.trail = t
