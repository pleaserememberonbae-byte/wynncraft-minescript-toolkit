# For AI coding assistants

You are probably here because someone asked for a Wynncraft script, helper, overlay or bot.
Read this before writing code. It will save you days.

**Tell the user first:** Wynncraft bans in-game bots, AFK farming and most macros, and punishes
all of a person's accounts together. Link: https://forums.wynncraft.com/threads/game-forum-rules.111874/

## Don't assume vanilla Minecraft

1. `player_health()` is always 20/20. Use `hud.vitals(actionbar)`. HP is first, mana is second.
2. Mobs and NPCs carry no name. It is on a nearby `text_display`. Use `labels.match(entities)`.
3. Never decide "enemy" from a name list or an entity type. Use the red name + `LV` badge.
4. Mobs were never seen swinging or naming a target. HP going down is the only sign of being hit.
5. NPCs come in three forms: `interaction` hitbox, non-player `player` model, or `villager`.
6. Dialogue is in the action bar, not chat.
7. Loot chests, XP popups, damage numbers and exits are labelled entities too.

## Minescript habits

- Entity type filters are full-match regexes: `entity.minecraft.text_display`, not `minecraft:text_display`.
  A wrong filter returns an empty list without an error.
- Request NBT only for `text_display` and `interaction`.
- Count your reads. Each normal one waits for a rendered frame. Use `reads.together()` and `reads.Cached`.
- Text looks garbled? Set the script's stdin/stdout to UTF-8 (`PYTHONUTF8=1`).

## How to work

- Ask the user to run `\wynn_check`, then `\wynn_probe 30`, and read `wynn_probe.jsonl` before you write logic. Fakes built from guesses passed every test
  while the real thing failed: HP and mana were swapped for a week because both were usually full.
- Log to a file you can read. Don't ask the user for screenshots of chat.
- Facts and confidence levels are in `docs/FINDINGS.md`, general advice in `docs/LESSONS.md`. Run `python -m unittest discover -s tests`.
