"""The watching loop: game picture -> readings -> events for the UI thread."""
from __future__ import annotations

import collections
import queue
import threading
import time

import cv2

import glyphs as G
import reader as R


class Monitor(threading.Thread):
    """Runs in the background and reports what happens at the roulette table.

    The picture comes from the screen while the game is on top and nothing of
    ours covers the spot; otherwise from the off-screen helper (background.py),
    so reading goes on after Alt+Tab.

    Events put on the queue:
      ("status", state, source)                    state changed
      ("result" | "correct", n, conf, image, src)  a spin result (or a fix of the last one)
      ("unreadable", None, 0, image, src)          a result showed but could not be read
      ("missed", frames)                           a round ended and nothing was read
      ("break",)                                   the game was out of view for a while
      ("pathcheck", diff)                          screen and helper pictures compared
      ("error", text)
    """

    INTERVAL = 0.2
    TABLE_MEMORY = 150.0     # seconds after a result during which missed rounds are reported
    PATH_CHECK_EVERY = 20.0  # while reading the screen, compare it with the helper's view

    def __init__(self, out: "queue.Queue", clock=time.monotonic, sleep=time.sleep, background=None) -> None:
        super().__init__(daemon=True)
        self.out = out
        self.clock, self.sleep = clock, sleep
        self.background = background
        self.active = threading.Event()       # watching (not paused)
        self.blocked = threading.Event()      # our own window covers the watched patch
        self.stopping = threading.Event()
        self._status = None

    def _set_status(self, s: str, source: str | None = None) -> None:
        if (s, source) != self._status:
            self._status = (s, source)
            self.out.put(("status", s, source))

    def _picture(self):
        """(patch, source) for this tick; patch is None when the game cannot be seen."""
        if not self.blocked.is_set() and R.game_showing():
            return R.grab_patch(), "screen"
        if self.background is not None:
            patch = self.background.grab()
            if patch is not None:
                return patch, "background"
        return None, None

    def run(self) -> None:
        model = G.DigitModel()
        watcher = R.Watcher()
        recent = collections.deque(maxlen=45)      # ~18 s of frames, for diagnosing missed spins
        last_kept = 0.0
        hidden_since = None
        timer_seen = False
        timer_gone_at = None
        event_in_gap = False
        last_result_at = -1e9
        last_error = -1e9
        last_path_check = -1e9
        while not self.stopping.is_set():
            t0 = self.clock()
            try:
                patch, source = self._picture() if self.active.is_set() else (None, None)
                if patch is None:
                    self._set_status("hidden" if self.active.is_set() else "paused")
                    if hidden_since is None:
                        hidden_since = t0
                    timer_seen, timer_gone_at = False, None
                    self.sleep(0.3)
                    continue
                if hidden_since is not None:
                    if t0 - hidden_since > 3.0:
                        self.out.put(("break",))    # spins may have passed unseen
                    hidden_since = None
                if (source == "screen" and self.background is not None
                        and t0 - last_path_check >= self.PATH_CHECK_EVERY):
                    last_path_check = t0
                    other = self.background.grab()
                    if other is not None:
                        self.out.put(("pathcheck", float(cv2.absdiff(patch, other).mean())))

                reading = R.analyze(R.diamond_of(patch), model)
                if t0 - last_kept >= 0.4:
                    recent.append(patch)
                    last_kept = t0
                ev = watcher.feed(reading, t0)
                if ev is not None:
                    event_in_gap = True
                    if ev.number is not None:
                        last_result_at = t0
                    self.out.put((ev.kind, ev.number, ev.confidence, R.diamond_of(patch).copy(), source))

                timer = R.timer_present(R.timer_of(patch))
                if timer:
                    # A whole round went by and no result was read. Only trusted
                    # shortly after a real result, i.e. while at the roulette table
                    # (other tables in the game may show a similar countdown).
                    if (timer_seen and timer_gone_at is not None
                            and t0 - timer_gone_at >= 6.0 and not event_in_gap
                            and t0 - last_result_at <= self.TABLE_MEMORY):
                        self.out.put(("missed", list(recent)))
                    timer_seen, timer_gone_at, event_in_gap = True, None, False
                elif timer_seen and timer_gone_at is None:
                    timer_gone_at = t0
                self._set_status("diamond" if reading.present else ("betting" if timer else "watching"), source)
            except Exception as exc:  # keep watching whatever happens
                if t0 - last_error > 5.0:
                    self.out.put(("error", repr(exc)))
                    last_error = t0
            spent = self.clock() - t0
            if spent < self.INTERVAL:
                self.sleep(self.INTERVAL - spent)
