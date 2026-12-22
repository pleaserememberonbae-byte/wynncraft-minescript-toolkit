"""Build the quest database from the Wynncraft wiki (wynncraft.wiki.gg).

    python build_quests.py           # use the cached download in cache/
    python build_quests.py --fetch   # re-download the quest table and every quest page

Writes quests.json (what the bot reads) and QUESTS.md (for people). Dialogue is not kept:
only each stage's objective line, coordinates, mobs and mechanic tags worked out from the
walkthrough text. Source: the wiki's Quests Cargo table plus each quest's page.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, "cache")
API = "https://wynncraft.wiki.gg/api.php"
UA = {"User-Agent": "Mozilla/5.0 (quest-doc script)"}


def api(params):
    req = urllib.request.Request(API + "?" + urllib.parse.urlencode(params), headers=UA)
    return json.load(urllib.request.urlopen(req, timeout=60))


def cargo_all(table, fields):
    rows, off = [], 0
    while True:
        d = api({"action": "cargoquery", "tables": table, "fields": fields, "limit": 500, "offset": off, "format": "json"})
        got = [r["title"] for r in d.get("cargoquery", [])]
        rows += got
        if len(got) < 500:
            return rows
        off += 500
        time.sleep(1.0)


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    json.dump(cargo_all("NPCs", "_pageName=page,name,location,xcoordinate,zcoordinate,questinvolved"),
              open(os.path.join(CACHE, "npcs.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(cargo_all("Mobs", "_pageName=page,name,type,level,health,ai_type,abilities,damage,defense,weakness,location"),
              open(os.path.join(CACHE, "mobs.json"), "w", encoding="utf-8"), ensure_ascii=False)
    cargo = api({"action": "cargoquery", "tables": "Quests", "limit": 500, "format": "json",
                 "fields": "_pageName=page,name,length,location,combatLevel,miningLevel,woodcuttingLevel,"
                           "farmingLevel,fishingLevel,npc,requiredQuest,requiredItem,reward,emeralds,"
                           "experience,type,province,tags"})
    json.dump(cargo, open(os.path.join(CACHE, "cargo.json"), "w", encoding="utf-8"), ensure_ascii=False)
    pages, names = {}, [r["title"]["page"] for r in cargo["cargoquery"]]
    for i in range(0, len(names), 40):
        d = api({"action": "query", "prop": "revisions", "rvprop": "content", "rvslots": "main",
                 "titles": "|".join(names[i:i + 40]), "format": "json", "redirects": 1})
        redir = {r["to"]: r["from"] for r in d["query"].get("redirects", [])}
        for p in d["query"]["pages"].values():
            if "revisions" in p:
                pages[redir.get(p["title"], p["title"])] = p["revisions"][0]["slots"]["main"]["*"]
        time.sleep(1.0)
    json.dump(pages, open(os.path.join(CACHE, "pages.json"), "w", encoding="utf-8"), ensure_ascii=False)


# ---------------------------------------------------------------- wikitext helpers
def unlink(s):
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s or "")
    s = re.sub(r"\{\{CBIcon\|[^}]*\}\}", "", s)
    s = re.sub(r"\{\{MapLink\|x=(-?\d+)\|y=(-?\d+)\|z=(-?\d+)[^}]*\}\}", r"[\1, \2, \3]", s)
    s = re.sub(r"\{\{c\|[^|]*\|([^}]*)\}\}", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = s.replace("'''", "").replace("''", "").replace("&nbsp;", " ")
    return re.sub(r"\s+", " ", s).strip()


COORD3 = re.compile(r"\[?\s*(-?\d{2,5})\s*,\s*(-?\d{1,3})\s*,\s*(-?\d{2,5})\s*\]?")
COORD2 = re.compile(r"(?<![\d,-])(-?\d{3,5})\s*,\s*(-?\d{3,5})(?![\d,])")


def coords(text):
    out = [[int(a), int(b), int(c)] for a, b, c in COORD3.findall(text)]
    if not out:
        out = [[int(a), None, int(b)] for a, b in COORD2.findall(text)]
    return out


def ai_cell(c):
    m = re.search(r"\{\{AI\|([^}|]*)", c)
    return m.group(1).strip() if m else unlink(c)


def mob_tables(text):
    mobs = []
    for tbl in re.findall(r"\{\{MobTable\}\}(.*?)\n\|\}", text, re.S):
        for row in re.split(r"\n\|-", tbl):
            cells = [c.strip() for c in re.findall(r"^\|\s*(.*)$", row, re.M)]
            cells = [c for c in cells if not c.startswith("[[File:")]
            if len(cells) >= 3:
                name = unlink(cells[0])
                if name and not name.lower().startswith(("image", "name")):
                    mobs.append({"name": name, "level": unlink(cells[1]), "hp": unlink(cells[2]),
                                 "ai": ai_cell(cells[3]) if len(cells) > 3 else "",
                                 "abilities": unlink(cells[4]) if len(cells) > 4 and unlink(cells[4]) not in ("-", "") else ""})
    return mobs


# what a stage asks for: from its objective line
KINDS = [
    ("talk", r"\b(talk|speak|ask|tell|report|meet|greet|convince|confront|present|show|give .* to|hand)\b"),
    ("kill", r"\b(kill|slay|defeat|destroy|fight|eliminate|exterminate|hunt|beat|clear)\b"),
    ("defend", r"\b(defend|escort|protect|survive)\b"),
    ("collect", r"\b(collect|gather|obtain|bring|retrieve|fetch|acquire|get \d|deliver|pick up|loot|buy|purchase|craft|mine|fish)\b"),
    ("interact", r"\b(interact|right.?click|click|use|open|pull|press|place|inspect|investigate|search|read|ring|light|activate|examine|check|throw|drink|put|plant|break|unlock|cut|cast|sort|choose|make your choice|pray)\b"),
    ("solve", r"\b(solve|puzzle|riddle|complete the (parkour|challenge|course|trial)|parkour)\b"),
    ("wait", r"\b(watch|witness|wait|listen|observe|rest|sleep)\b"),
    ("go", r"\b(go|head|travel|walk|enter|return|reach|exit|leave|follow|ride|explore|find|look for|encounter|catch up|jump|climb|cross|make (your|their) way|continue|descend|ascend|run|escape|sail|move|venture|proceed|track|chase|board|uncover)\b"),
]
# what the walkthrough hints the stage needs (objective + notes)
TAGS = [
    ("puzzle", r"\b(puzzles?|riddles?|levers?|pressure plates?|combination|solve|the code|password)\b"),
    ("parkour", r"\b(parkour|jump boost|sprint.?jump|grappling|jump (across|onto|over|up to|to the|between))\b"),
    ("boss", r"\b(boss|mini.?boss)\b"),
    ("stealth", r"\b(sneak(ing)?|stealth|without being (seen|spotted|caught|noticed)|avoid (the )?guards|hide)\b"),
    ("timed", r"\b(time limit|\d+ seconds|timer|in time|before time runs out)\b"),
    ("maze", r"\b(maze|labyrinth)\b"),
    ("escort", r"\b(escort|defend|survive (against|the|waves|until|for)|waves? of)\b"),
    ("minigame", r"\b(minigame|mini-game|race|sorting|rhythm)\b"),
    ("vehicle", r"\b(boat|minecart|horse|airship|balloon|elevator|teleporter)\b"),
    ("spells", r"\b(cast(ing)? (a |your )?spells?)\b"),
    ("shop", r"\b(purchase|buy (a|an|the|\d+)|from the [a-z ]*merchant)\b"),
    ("choice", r"\b(choose|choice|decide)\b"),
    ("dark", r"\b(darkness|torch|lantern|light source)\b"),
    ("underwater", r"\b(underwater|under water|breathing|swim|dive)\b"),
    ("cutscene", r"\b(cutscene|cinematic)\b"),
]
SKIP_SECTIONS = re.compile(r"^(preview|trivia|navigation|tips|history|notes|gallery|bugs|synopsis|references|post-quest dialogue)", re.I)


def stage_sections(text):
    """[(heading, body)] in page order, one per objective-bearing section."""
    parts = re.split(r"^(=+)\s*(.*?)\s*=+\s*$", text, flags=re.M)
    out = []
    for i in range(1, len(parts) - 1, 3):
        head, body = parts[i + 1].strip(), parts[i + 2]
        if SKIP_SECTIONS.match(head):
            continue
        out.append((head, body))
    return out


def parse_stage(head, body):
    lines = body.split("\n")
    objective, notes = [], []
    for l in lines:
        s = l.strip()
        if s.startswith(("»", "&raquo;")):
            objective.append(unlink(s.lstrip("»").replace("&raquo;", "")))
        elif s.startswith(("*", ":", "{{Collapse", "[[File", "{|", "|", "!", "{{MobTable", "{{Title")):
            continue
        elif s.startswith("''") and s.endswith(":''"):
            continue
        else:
            t = unlink(s)
            if len(t) > 3:
                notes.append(t)
    obj = " / ".join(o for o in objective if o)
    note = " ".join(notes)
    kinds = [k for k, rx in KINDS if re.search(rx, obj, re.I)] or (["go"] if coords(obj) else ["unknown"])
    tags = sorted({t for t, rx in TAGS if re.search(rx, obj + " " + note, re.I)})
    mobs = mob_tables(body)
    return {"heading": head, "objective": obj, "coords": coords(obj) or coords(note)[:3],
            "coords_in_objective": bool(coords(obj)), "kinds": kinds, "tags": tags,
            "mobs": mobs, "note_words": len(note.split())}


def build():
    cargo = json.load(open(os.path.join(CACHE, "cargo.json"), encoding="utf-8"))
    pages = json.load(open(os.path.join(CACHE, "pages.json"), encoding="utf-8"))
    npcs = json.load(open(os.path.join(CACHE, "npcs.json"), encoding="utf-8")) if os.path.exists(os.path.join(CACHE, "npcs.json")) else []
    mobdb = json.load(open(os.path.join(CACHE, "mobs.json"), encoding="utf-8")) if os.path.exists(os.path.join(CACHE, "mobs.json")) else []
    mob_by_name = {}
    for r in mobdb:
        mob_by_name.setdefault(unlink(r.get("name") or r["page"]).lower(), r)
    quests = []
    for row in (r["title"] for r in cargo["cargoquery"]):
        text = pages.get(row["page"], "")
        info = dict(re.findall(r"^\|\s*(\w+)\s*=\s*(.*)$", text.split("}}\n", 1)[0], re.M))
        stages = []
        for head, body in stage_sections(text):
            st = parse_stage(head, body)
            if st["objective"] or (re.match(r"(stage|segment|room|part|floor|day)", head, re.I)):
                stages.append(st)
        # NPCs tied to this quest, with their map position, to place stages that give no coordinates
        qn = unlink(row["name"]) or row["page"]
        qnpcs = []
        for r in npcs:
            if qn.lower() in unlink(r.get("questinvolved") or "").lower() and r.get("xcoordinate") and r.get("zcoordinate"):
                try:
                    qnpcs.append({"name": unlink(r.get("name") or r["page"]), "x": int(str(r["xcoordinate"]).split(";")[0]),
                                  "z": int(str(r["zcoordinate"]).split(";")[0]), "location": unlink(r.get("location", ""))})
                except ValueError:
                    pass
        for st in stages:
            if not st["coords"]:
                for n in qnpcs:
                    if n["name"] and re.search(r"\b" + re.escape(n["name"]) + r"\b", st["objective"], re.I):
                        st["npc_hint"] = n
                        break
            for mb in st["mobs"]:
                mi = mob_by_name.get(mb["name"].lower())
                if mi:
                    mb.update({k.replace(" ", "_"): unlink(mi.get(k, "")) for k in ("ai type", "abilities", "damage", "weakness", "defense", "health") if mi.get(k)})
        prof = {k[:-5]: int(row[k]) for k in ("miningLevel", "woodcuttingLevel", "farmingLevel", "fishingLevel")
                if (row.get(k) or "").strip().isdigit()}
        lvl = (row.get("combatLevel") or info.get("level") or "").strip()
        quests.append({
            "name": unlink(row["name"]) or row["page"], "page": row["page"],
            "url": "https://wynncraft.wiki.gg/wiki/" + urllib.parse.quote(row["page"].replace(" ", "_")),
            "level": int(lvl) if lvl.isdigit() else None, "professions": prof,
            "length": row.get("length", ""), "difficulty": unlink(info.get("difficulty", "")),
            "type": row.get("type") or unlink(info.get("type", "")) or "Normal",
            "province": unlink(row.get("province", "")), "location": unlink(row.get("location", "")),
            "npc": unlink(row.get("npc", "")),
            "requires_quests": [unlink(x) for x in re.findall(r"\[\[[^\]]+\]\]", row.get("requiredQuest") or "")],
            "requires_items": unlink(row.get("requiredItem", "")),
            "xp": unlink(row.get("experience", "")), "emeralds": unlink(row.get("emeralds", "")),
            "rewards": [unlink(x) for x in re.split(r"\n\*", "\n" + (row.get("reward") or "")) if unlink(x)],
            "npcs": qnpcs, "stages": stages,
        })
    quests.sort(key=lambda q: (q["level"] if q["level"] is not None else 999, q["name"]))
    for q in quests:
        q["automation"] = grade(q)
    json.dump(quests, open(os.path.join(HERE, "quests.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    write_md(quests)
    return quests


HARD = ("puzzle", "parkour", "stealth", "maze", "minigame", "timed")


def grade(q):
    """Rough automation tier. A: walk/talk/interact only. B: also fights/collects (needs the
    combat module). C: has stages that need handoff or quest-specific scripting."""
    kinds = {k for s in q["stages"] for k in s["kinds"]}
    tags = {t for s in q["stages"] for t in s["tags"]}
    hard = sorted(tags & set(HARD))
    nocoord = sum(1 for s in q["stages"] if not s["coords"])
    if not q["stages"]:
        return {"tier": "?", "why": ["no walkthrough on the wiki"], "hard": [], "no_coord_stages": 0}
    why = []
    tier = "A"
    if kinds & {"kill", "collect"} or "boss" in tags or "escort" in tags:
        tier = "B"
        why.append("combat/collecting")
    if hard:
        tier = "C"
        why.append("needs " + ", ".join(hard))
    if nocoord > len(q["stages"]) / 2:
        why.append("most stages have no coordinates")
    return {"tier": tier, "why": why, "hard": hard, "no_coord_stages": nocoord}


def write_md(quests):
    L = ["# Wynncraft quests", "",
         "Every quest in the wiki's quest table, built by `build_quests.py` from wynncraft.wiki.gg "
         "(content CC BY-NC-SA, see each link). Dialogue left out; objectives, coordinates and mobs kept.",
         "", "Automation tier: **A** walk/talk/interact only · **B** also fighting or collecting · "
         "**C** has puzzle/parkour/stealth/maze/minigame/timed stages · **?** no walkthrough.", "",
         "| Lv | Quest | Length | Province | Stages | Tier | Hard parts |", "|---|---|---|---|---|---|---|"]
    for q in quests:
        L.append("| %s | [%s](#%s) | %s | %s | %d | %s | %s |" % (
            q["level"] if q["level"] is not None else "?", q["name"],
            re.sub(r"[^a-z0-9 -]", "", q["name"].lower()).replace(" ", "-"),
            q["length"], q["province"], len(q["stages"]), q["automation"]["tier"], ", ".join(q["automation"]["hard"])))
    for q in quests:
        L += ["", "## " + q["name"], ""]
        L.append("Level %s · %s · %s · %s · start: %s at %s · [wiki](%s)" % (
            q["level"], q["length"] or "?", q["type"], q["province"] or "?", q["npc"] or "?", q["location"] or "?", q["url"]))
        extra = []
        if q["professions"]:
            extra.append("professions " + ", ".join("%s %d" % kv for kv in q["professions"].items()))
        if q["requires_quests"]:
            extra.append("after " + ", ".join(q["requires_quests"]))
        if q["requires_items"]:
            extra.append("needs " + q["requires_items"])
        if extra:
            L.append("Requires: " + "; ".join(extra))
        L.append("Rewards: %s XP, %s emeralds%s" % (q["xp"] or "?", q["emeralds"] or "?",
                                                   ("; " + "; ".join(q["rewards"])) if q["rewards"] else ""))
        a = q["automation"]
        L.append("Automation: tier **%s**%s" % (a["tier"], (" (" + "; ".join(a["why"]) + ")") if a["why"] else ""))
        L.append("")
        for i, s in enumerate(q["stages"], 1):
            c = " ".join("[%s, %s, %s]" % tuple("?" if v is None else v for v in xyz) for xyz in s["coords"][:2])
            if not c and s.get("npc_hint"):
                c = "%s ~[%d, ?, %d]" % (s["npc_hint"]["name"], s["npc_hint"]["x"], s["npc_hint"]["z"])
            mobs = ", ".join("%s (Lv %s, %s HP)" % (m["name"], m["level"], m["hp"]) for m in s["mobs"][:4])
            bits = [", ".join(s["kinds"])]
            if s["tags"]:
                bits.append("tags: " + ", ".join(s["tags"]))
            if mobs:
                bits.append("mobs: " + mobs)
            L.append("%d. %s%s — _%s_" % (i, s["objective"] or "(%s, no objective line)" % s["heading"],
                                         (" `" + c + "`") if c and not s["coords_in_objective"] else "", "; ".join(bits)))
    open(os.path.join(HERE, "QUESTS.md"), "w", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    if "--fetch" in sys.argv:
        fetch()
    qs = build()
    print(len(qs), "quests,", sum(len(q["stages"]) for q in qs), "stages")
