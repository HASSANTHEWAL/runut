"""Say what we are waiting for, so a slow AI call never looks like a hang."""

from __future__ import annotations

import sys
import threading
import time
from contextlib import contextmanager


@contextmanager
def waiting(what: str, *, limit: float, every: float = 15):
    """Print at once, then a short line every `every` seconds until done."""
    print(f"Waiting for {what}… (time limit {limit:g} s)", file=sys.stderr, flush=True)
    done = threading.Event()
    start = time.monotonic()

    def tick() -> None:
        while not done.wait(every):
            print(f"  still waiting for {what}: {time.monotonic() - start:.0f} s", file=sys.stderr, flush=True)

    thread = threading.Thread(target=tick, daemon=True)
    thread.start()
    try:
        yield
    finally:
        done.set()
        thread.join()
