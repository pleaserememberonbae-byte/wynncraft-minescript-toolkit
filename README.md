# Wynncraft Minescript Toolkit

**Read Wynncraft's HUD, mobs, NPCs and quests from Python. Notes and tested helpers for people (and LLMs like Claude, ChatGPT or Codex) scripting Wynncraft with [Minescript](https://minescript.net/).**

Wynncraft hides almost everything a script needs behind custom fonts and invisible entities.
Working that out took weeks of in-game recordings. This repo is the shortcut.

> **Using an AI assistant?** Point it at [AGENTS.md](AGENTS.md) first, then [docs/FINDINGS.md](docs/FINDINGS.md).

## Answers to the usual questions

| Question | Answer |
|---|---|
| Why does `player_health()` always say 20? | Real HP and mana are drawn in the **action bar** in a private font. HP is first, mana second. See `hud.vitals()` |
| Why does a mob have no name? | The name is a separate `text_display` entity about 2 blocks above its feet. See `labels.match()` |
| How do I tell an enemy from a guard or an NPC? | Red name + `LV` badge = enemy. `LV` without red = guard. `NPC` badge = NPC |
| Why can't I find NPC dialogue in chat? | It's in the action bar. Every page contains `to continue` |
| How do I read the tracked quest? | From the sidebar, after removing the padding characters. See `sidebar.tracked_quest()` |
| Why does `entities(type="minecraft:zombie")` return nothing? | The filter is a full-match regex on `entity.minecraft.zombie` |
| Why is my script so slow? | Most Minescript reads wait for the next rendered frame. See [Speed](docs/FINDINGS.md#speed) |

## What's inside

- `wynn_toolkit/hud.py`: HP, mana and dialogue from the action bar
- `wynn_toolkit/labels.py`: enemy / guard / NPC, names and levels
- `wynn_toolkit/sidebar.py`: tracked quest, objective and coordinates
- `wynn_toolkit/entities.py`: a small reader for entity NBT text
- `wynn_toolkit/nav.py`: A* path finding over blocks (steps, jumps, drops, water, hazards)
- `wynn_toolkit/reads.py`: faster reads: batching, caching, deadlines and timing
- `wynn_toolkit/live.py`: fetches the action bar, sidebar and name tags in game
- `wynn_check.py`: run `\wynn_check` in game to see whether everything can be read
- `wynn_probe.py`: run `\wynn_probe 30` to record what the game shows while you play
- `tools/build_quests.py`: builds a quest database from the Wynncraft wiki
- `docs/FINDINGS.md`: everything learned, marked by how sure it is
- `docs/LESSONS.md`: lessons for any Minecraft scripting project

It's plain Python with no dependencies. `reads.py`, `live.py` and the two commands need Minescript;
the rest works on text and entity data you pass in, so you can test it without the game.

```python
from wynn_toolkit import live, hud

print(hud.vitals(live.ActionBar().read()))
for body, label in live.nearby(16):
    print(label["kind"], label["name"], label["level"])
```

Copy the `wynn_toolkit` folder, `wynn_check.py` and `wynn_probe.py` into your `minescript` folder,
then run `\wynn_check` in game. Run the offline tests with
`python -m unittest discover -s tests`.

## Status

Recorded in December 2026 on Minecraft 1.21.11 (Fabric) with Minescript 5.0, at low levels only
(about 1 to 6). The offline tests include real recorded action bars. These cleaned-up modules
were extracted from a larger project and haven't themselves been run in game. Wynncraft updates can change any of this.
I'm taking a break from Wynncraft, so updates may be rare, but questions are welcome: open an
[issue](../../issues). Forks are welcome too.

## Read the rules first

Checked December 2026: Wynncraft's [rules](https://forums.wynncraft.com/threads/game-forum-rules.111874/)
ban in-game bots (rule 20), AFK farming (rule 19) and most macros (rule 2). A punishment applies
to all of your accounts. This repo only reads and explains; it has no bot, combat or input code.
Its uses include overlays, quest helpers, accessibility tools, data projects and private test
servers. Even a read-only tool can be disallowed, so ask a moderator if you're unsure.

## License

Code and notes: [MIT](LICENSE). Quest data isn't included. If you build it with
`tools/build_quests.py`, it comes from [wynncraft.wiki.gg](https://wynncraft.wiki.gg) under
CC BY-NC-SA. Not affiliated with Wynncraft, Minescript or Mojang. Written with Claude.
