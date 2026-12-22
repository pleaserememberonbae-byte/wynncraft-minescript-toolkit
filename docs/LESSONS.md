# Lessons for any Minecraft scripting project

None of this is specific to Wynncraft. All of it was learned by getting it wrong first.

## Test against recordings, not guesses

- Hand-made test data repeats your own wrong assumptions. Our tests passed for a week with HP and
  mana swapped, because the fake data was swapped too.
- Record a real session early (`wynn_probe.py`), then turn each surprise into a test.
- Check readings when values *differ*. Two full bars look right in either order.
- After a test fails, run the same test on the old code before deciding whose fault it is.
- Tests that write to the same file break each other when run side by side.

## Lag and slow reads

- Measure milliseconds per read first. It explains most "my script is dumb" problems.
- Reads that don't depend on each other should be sent together.
- Not everything needs checking every pass. Health is urgent; the sidebar can wait half a second.
- If a decision took too long, throw it away. Acting on old information is worse than waiting.
- Scale deadlines to the measured speed. A fixed timeout that's fine at 160 fps fails at 20.

## Finding a path

- Search over the cells your feet can be in, not over blocks. Slabs, stairs and paths change height.
- Read blocks in chunks (8x8x8 here) and cache them for a while. Single-block reads are far too slow.
- Never cut wall corners diagonally. Bodies are 0.6 wide.
- Treat unknown blocks as unsafe, and give ledges and water an extra cost instead of banning them.
- When there's no full path, return the closest reachable point and say it's partial.

## Failing well

- Clean up in the right order: whatever must stop first goes first, and each step has its own guard.
- Say why in one plain sentence. "This window runs at 9 fps" gets fixed; "stale client" doesn't.
- Write everything you print to a file too, so nobody has to send screenshots.
- Bake checks into normal use. Nobody wants to run a separate test command over and over.
- A silent empty result is the worst bug. One wrong entity filter returned nothing for days.
