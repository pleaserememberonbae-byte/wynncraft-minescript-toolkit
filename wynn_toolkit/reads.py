"""Faster, safer Minescript reads. Import this before any other Minescript call.

A normal Minescript read waits for the next rendered frame, so ten reads cost ten frames.
Send them together, cache what can't change, and give every read a deadline.
"""
import sys
import time

import minescript as m

# Minescript talks UTF-8 over stdin/stdout, but Python on Windows may read it as cp1252,
# which garbles every Wynncraft glyph.
for _stream in (sys.stdin, sys.stdout):
    try:
        if (_stream.encoding or "").lower().replace("-", "") != "utf8":
            _stream.reconfigure(encoding="utf-8")
    except Exception:
        pass

STATS = {}          # name -> [calls, seconds]


def _tally(name, started):
    row = STATS.setdefault(name, [0, 0.0])
    row[0] += 1
    row[1] += time.perf_counter() - started


def read(fn, *args, timeout=1.5, **kwargs):
    """One read with a deadline. Raises TimeoutError instead of hanging forever."""
    started = time.perf_counter()
    try:
        return fn.as_async(*args, **kwargs).wait(timeout=timeout)
    finally:
        _tally(getattr(fn, "name", "read"), started)


def together(*requests, timeout=1.5):
    """Several independent reads for about the price of one.

        pos, hp, near = together(m.player_position, m.player_health,
                                 (m.entities, {"max_distance": 16}))
    """
    started = time.perf_counter()
    futures = []
    for r in requests:
        fn, kwargs = r if isinstance(r, tuple) else (r, {})
        futures.append(fn.as_async(**kwargs))
    try:
        return [f.wait(timeout=max(.01, timeout - (time.perf_counter() - started))) for f in futures]
    finally:
        _tally("together x%d" % len(futures), started)


class Cached:
    """Keep a value for `seconds`. Use math.inf for things like your own name."""

    def __init__(self, fn, seconds):
        self.fn, self.seconds, self.until, self.value = fn, seconds, None, None

    def __call__(self):
        now = time.monotonic()
        if self.until is None or now >= self.until:
            self.value = self.fn()
            self.until = now + self.seconds
        return self.value


def screen_open():
    """Is a menu open? Asks the script loop first, which doesn't wait for a frame, and only
    trusts it for "no". Anything else is asked again the normal way."""
    try:
        with m.script_loop:
            if read(m.screen_name) is None:
                return False
    except Exception:
        pass
    return read(m.screen_name) is not None


def frame_ms(samples=6):
    """Milliseconds per normal read, which is about one frame of THIS game window."""
    started = time.perf_counter()
    for _ in range(samples):
        read(m.player_position)
    return (time.perf_counter() - started) * 1000 / samples


def report(top=8):
    """Where the time went, slowest first."""
    rows = sorted(STATS.items(), key=lambda kv: -kv[1][1])[:top]
    return ", ".join("%s %dx%.0fms" % (k, n, s * 1000 / max(1, n)) for k, (n, s) in rows)
