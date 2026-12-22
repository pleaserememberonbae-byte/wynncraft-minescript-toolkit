# Findings: how Wynncraft looks to a client-side script

Recorded December 2026, Minecraft 1.21.11 Fabric, Minescript 5.0, levels 1 to 6.
**[seen]** = in in-game recordings. **[likely]** = fits the evidence but wasn't fully checked.

## HP and mana

- [seen] Vanilla hearts stay at 20/20 while the real HP drops (seen at 5/101).
- [seen] The action bar shows `HP/max` then `mana/max` in private-use glyphs. Digits are
  U+E010 to U+E019, slash is U+E01F. U+CFFxx and U+D0002 are spacing inside a number.
- [seen] The second pair drops when casting and refills. Basic attacks cost no mana.
- The action bar is a private field on Minecraft's `Gui`. Reach it by reflection. Mojang name
  first, Fabric 1.21.11 name second:

| What | Names |
|---|---|
| Action bar text / timer | `overlayMessageString` `field_2018` / `overlayMessageTime` `field_2041` |
| Title / subtitle / timer | `title` `field_2016` / `subtitle` `field_2039` / `titleTime` `field_2023` |
| Boss bars | `bossOverlay` `field_2030`, then its map `events` `field_2060` |

  The text stays set after it fades, so only trust it while its timer is above 0.

## Name tags

- [seen] Names are `text_display` entities, usually 2.01 blocks above the body's feet and directly over it.
- [seen] The text is in NBT as nested `extra` components, each with its own colour.
- [seen] Badges are drawn as pills: letters U+E030 to U+E049 are A to Z, digits U+E050 to U+E059.
  Mobs and guards have `LV` + number, NPCs have `NPC`.
- [seen] A second, plainer copy of the level uses U+E00B U+E015 ("LV") and digits U+E020 to U+E029.
- [seen] Enemy names are red. Ragni's guard golem has an `LV` badge and a name that isn't red.
- [seen] Mobs in a pack stand inside each other. About a quarter of enemy labels had two or more
  bodies equally close, so "nearest body" alone isn't enough.
- [seen] XP popups look like `[+7 Combat XP]` and are also `text_display` entities.

## Mobs

- [seen] Many are ordinary entities (`zombie`, `skeleton`, `slime`) under a custom name.
- [seen] Some are an invisible `interaction` hitbox plus an `item_display` model, for example
  Zombie Grook and Raised Sorcerer.
- [seen] No recorded mob swung its arm or exposed a target while attacking.
- [seen] The wiki's mob list misses some real ones, such as Shroombones.

## NPCs and dialogue

- [seen] Forms: `interaction` (Aledar, Tasim, Lieutenant), a `player` model (Therck) and `villager` (Klafson).
- [seen] Player-model NPCs have odd names such as U+E000. Real players have version-4 UUIDs;
  use that so you never click on a person.
- [seen] Dialogue pages are in the action bar and contain `to continue`. Sneak advances them.
  Text types out gradually, speakers change per page, and dialogue can start without a click.

## Quests and the sidebar

- [seen] `Tracked Quest:`, quest name, then the objective wrapped over lines.
- [seen] Lines are padded with runs of U+00C0 and private-use glyphs. Strip them.
- [seen] The live objective can lack the wiki's final full stop. Compare words, not strings. But a
  quest can have two steps that differ only by punctuation, so prefer an exact match when there is one.
- [seen] The compass (world spawn position) points at the tracked objective.
- Class and combat level aren't on the sidebar. They're in the Character Info menu. [likely] Party
  rows such as `- [||58||] Name [5]` end in the combat level.
- From the wiki's 159 quests: 1,716 steps, about half with coordinates, about 10% needing parkour,
  puzzles, stealth or timing. 75 steps happen in far-off instances you can only be teleported to.

## Weapons

- [seen] A Shaman relik was a `minecraft:potion` with custom model data. Class and attack speed are in the
  lore (`Shaman/Skyseer`, `Class Type`, `1.5 hits/s`).

## Speed

- [seen] A Minescript call normally runs on the render loop, so each one costs about a frame:
  6 ms at 160 fps, 100 ms at 10 fps. One early version made hundreds per decision and took 1.2 s.
  Batching and caching brought it to about 0.12 s.
- Send several calls with `.as_async()` before waiting for any of them.
- Cache what can't change: Java class/member lookups, your own name, hitbox sizes.
- `with minescript.script_loop:` is meant to skip the frame wait for simple reads. [likely] Good for
  `screen_name()`. Don't use it for entity lists or input, and recheck anything important normally.
- The first Java read of each kind can take 1 to 4 s. Allow for that before calling it a timeout.
- A background window may be throttled. Vanilla's "Reduce FPS when: AFK" dropped one to about 10 fps.
- Put a timeout on every read. One blocked read can freeze a script while a key is still held down.
