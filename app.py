"""ROB RUN roulette analyzer - a bar that sits on top of the game.

Run:  python app.py        (or double-click run.bat)

It reads each spin's result from the game's result diamond (also while the
game is behind other windows), keeps the history in history.csv and shows the
bets the data leans to - outside bets and numbers - together with how far
that lean can be trusted and how much to stake. The PRO button swaps that
for one decision per spin, made the way a professional would: skip, wait
or bet.

The bar is shown only while the game (or the bar itself) is the active
window; it keeps watching while hidden.
"""
from __future__ import annotations

import base64
import csv
import ctypes
import json
import os
import queue
import sys
import time
import tkinter as tk
import webbrowser
from ctypes import wintypes
from datetime import datetime
from tkinter import font as tkfont

import cv2

import background as B
import engine as E
import reader as R
from monitor import Monitor
from texts import Lang

HERE = os.path.dirname(os.path.abspath(__file__))
HISTORY = os.path.join(HERE, "history.csv")
CAPTURES = os.path.join(HERE, "captures")
CONFIG = os.path.join(HERE, "config.json")
EVENTS_LOG = os.path.join(HERE, "events.log")
MAX_CAPTURES = 400
MAX_MISSED_DUMPS = 8

BG, PANEL, BORDER = "#15171c", "#1e2128", "#3a3f4b"
TEXT, MUTED = "#eceef2", "#9aa1ad"
AMBER, GOOD, WARN = "#f2b33d", "#3ddc97", "#ff7b72"
CHIP = {"red": "#cf3030", "black": "#2a2c33", "green": "#2f9e55"}
F_TITLE = ("Segoe UI", -16, "bold")
F_BODY = ("Segoe UI", -13)
F_HEAD = ("Segoe UI", -13, "bold")
F_SMALL = ("Segoe UI", -12)
F_LINK = ("Segoe UI", -12, "underline")
CREDIT_TEXT = "Developed by @0xWise"
CREDIT_URL = "https://x.com/0xWise"
F_CHIP = ("Segoe UI", -14, "bold")
F_CALL = ("Segoe UI", -18, "bold")     # the professional's call
N_CHIPS = 6
BOX_W, BOX_H = 500, 108         # the suggestion box inside the bar
CTL_W = 224                     # the block of buttons and status
DETAILS_W = BOX_W + 20 + N_CHIPS * 36 + 2 + 8 + CTL_W + 16 - 24    # text width of the details: the bar less a margin
CELL = "#262a33"                # background of a pick
TIMED = ("auto", "recovered")   # result sources whose timestamp is the moment of the spin

# How a pick's evidence level shows: its frame, and the one-word confidence.
LEVEL_EDGE = {E.NO_EVIDENCE: BORDER, E.WEAK: BORDER, E.WATCH: AMBER, E.CONFIRMED: GOOD}
CONFIDENCE = {E.NO_EVIDENCE: ("conf.low", MUTED), E.WEAK: ("conf.low", MUTED),
              E.WATCH: ("conf.mid", AMBER), E.CONFIRMED: ("conf.high", GOOD)}
# Below this weight on every ingredient of the rating (see engine.lean) the
# results look like chance, and the picks are said to be a random choice.
LEAN_MIN = 0.02
# The outside picks, in the order they are shown: caption, bets, pick labels.
OUTSIDE_PICKS = (
    (None, ("red", "black"), None),                                  # caption and labels are translated
    ("Even | Odd", ("even", "odd"), ("Even", "Odd")),
    ("1-18 | 19-36", ("low", "high"), ("1-18", "19-36")),
    ("1st | 2nd | 3rd", ("dozen1", "dozen2", "dozen3"), ("1st", "2nd", "3rd")),
)
CELL_WIDTHS = (70, 82, 96, 104)
STATUS_COLOR = {"paused": MUTED, "hidden": AMBER}
# PRO mode. Session limits are shares of the bankroll brought to the table.
STOP_LOSS, STOP_WIN = 0.20, 0.30
PRO_LIST_MAX = 15               # the longest list of numbers that fits on one line of the call
PRO_LIGHT = {"skip": WARN, "wait": AMBER, "hold": AMBER, "bet": GOOD}
PRO_HEAD = {"skip": TEXT, "wait": AMBER, "hold": AMBER, "bet": GOOD}

_user32 = ctypes.windll.user32
_user32.GetForegroundWindow.restype = wintypes.HWND
_user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
_user32.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
_user32.FindWindowW.restype = wintypes.HWND
_user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
_user32.GetAncestor.restype = wintypes.HWND
_user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]


def pct(x: float, digits: int = 1) -> str:
    return f"{100 * x:.{digits}f}%"


def money(x: float) -> str:
    """Amounts as the game shows them; small bankrolls keep their decimals."""
    if abs(x) >= 100 or float(x).is_integer():
        return f"{int(round(x)):,}"
    return f"{x:,.2f}".rstrip("0").rstrip(".")


def strength(e: float, huge: str = "") -> str:
    """An evidence value as shown to the player: 10 puts a bet on watch, 100 confirms it.

    huge is what to say instead of a figure of seven digits or more.
    """
    if e >= 1e6 and huge:
        return huge
    if e >= 10:
        return f"{e:,.0f}"
    return f"{e:.1f}" if e >= 1 else f"{e:.2f}"


def kelly_percent(edge: float, odds: float) -> int:
    """Half of the Kelly fraction as a percentage of the bankroll, capped at 10%.

    edge is the expected gain per unit staked, odds what a win pays on top of
    the stake. 0 when there is no edge.
    """
    if edge <= 0 or odds <= 0:
        return 0
    return max(1, min(10, round(50 * edge / odds)))


def stake_percent(s: E.Signal, pay: E.Payouts = E.STANDARD) -> int:
    """Stake for a confirmed bet, as a percentage of the bankroll.

    Half Kelly from the conservative (lower-bound) win rate, capped at 10%.
    0 when that lower bound is not yet profitable.
    """
    return kelly_percent(s.ev_low, s.hyp.total_return(pay, s.k) - 1.0)


CHIP_VALUE = R.CHIP_VALUES[0]          # the game's smallest chip
FEW_CHIPS = 20                         # a bankroll worth fewer chips than this: one chip is over 5% of it
RESUME_WITHIN = 6.0                    # seconds: a countdown back this soon, with no spin, never really ended
SESSION_KEEP = 30 * 60                 # seconds: a bar reopened within this carries on with the same session


def no_tally() -> list:
    """Empty tallies: outside picks played, won, net units; number picks played, won, net units;
    spins the professional judged, bets called, bets won, net units."""
    return [0, 0, 0.0, 0, 0, 0.0, 0, 0, 0, 0.0]


class App:
    def __init__(self, selftest: str | None = None) -> None:
        R.enable_dpi_awareness()
        self.selftest = selftest
        self.persist = selftest is None
        self.analyzer = E.Analyzer()
        self.meta: list[tuple[str, str]] = []       # (time, source) for each result
        self.missed = 0
        self.gap_pending = False                    # a spin went by without a recorded result
        self.notice: tuple[str, str] | None = None  # (kind, extra text) shown instead of the suggestion
        self.expanded = False
        self.paused = False
        self.events: "queue.Queue" = queue.Queue()
        self._last_mode = None
        self._status_key = None
        self._path_checks = 0
        self._offer = None                          # what is suggested for the next spin
        self._paper_log: list = []                  # per scored result: (offer, deltas)
        self._preview_src = None
        self.cfg = self._load_config()
        self.lang = Lang(self.cfg.get("lang", "ar"))
        self.bankroll = self._as_int(self.cfg.get("bankroll"))
        self.pro = bool(self.cfg.get("pro", False))  # show the professional's call instead of the pick grid
        self.paper = no_tally()                     # how the picks and the professional's calls did
        paper = self.cfg.get("picks4")              # tallies for the current way of picking
        if isinstance(paper, list) and len(paper) == len(self.paper):
            self.paper = list(paper)
        self._lean = (0.0, 0.0, 0.0)                # how far each ingredient of the rating is trusted now
        self._top = None                            # the strongest candidate, whatever its level
        self._num_lead = None                       # what the suggested numbers are based on
        self._bet_numbers: list = []                # every number of a bet with real evidence, best first
        self._stake_numbers: list = []              # the numbers the stake of the coming spin goes on
        # The player's chips, read from the game's tray during betting.
        self.bank_auto: int | None = None           # chips held at the start of the current betting phase
        self.tray: tuple | None = None              # the same chips, counted per kind of chip
        self._phase_first = self._phase_last = None
        self._round = None                          # the round being played: stake, chips before and left, result
        self.session = [0, 0]                       # staked, returned, in this session
        if self.persist:                            # closing and reopening the bar does not end a session
            self.session = self._kept_session(self.cfg, datetime.now())
        # What the game was seen to pay: total returned per chip, by kind of bet.
        obs = self.cfg.get("payouts_seen")
        self.observed = {k: [float(x) for x in (obs or {}).get(k, [])][-20:] for k in ("straight", "dozen", "even")}
        self.pay = E.STANDARD
        self._update_payouts()
        if self.persist:
            self._load_history()
            try:        # keep the event log from growing without bound
                if os.path.getsize(EVENTS_LOG) > 1_000_000:
                    with open(EVENTS_LOG, "rb") as f:
                        tail = f.read()[-300_000:]
                    with open(EVENTS_LOG, "wb") as f:
                        f.write(tail[tail.find(b"\n") + 1:])
            except OSError:
                pass
            self._log(f"start: {len(self.analyzer.results)} results loaded, "
                      f"{sum(self.analyzer.offset_counts())} consecutive pairs"
                      + (f"; session carried on: staked {self.session[0]}, returned {self.session[1]}"
                         if self.session[0] else ""))
        self.monitor = Monitor(self.events)
        self._build_ui()
        self.refresh()
        self.background = None
        self._visible = True
        self._away_ticks = 0
        self._grace_until = time.monotonic() + 4.0   # stay visible briefly at start
        if selftest is None:
            try:
                self.background = B.BackgroundView(self.root)
                self.monitor.background = self.background
            except Exception as exc:        # reading still works while the game is on top
                self._log(f"background view unavailable: {exc!r}")
            self._tend_background()
            self.monitor.active.set()
            self.monitor.start()
            self.root.after(300, self._sync_visibility)
        self.root.after(100, self._pump)
        self.root.after(400, self._check_overlap)
        self.root.after(2000, self._keep_on_top)

    # ---- persistence -------------------------------------------------
    @staticmethod
    def _as_int(value) -> int:
        try:
            return max(0, int(value))
        except (TypeError, ValueError):
            return 0

    def _load_config(self) -> dict:
        try:
            with open(CONFIG, encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    @staticmethod
    def _kept_session(cfg: dict, now: datetime) -> list:
        """What was staked and returned in the session the bar was last closed in, if it is still going.

        The bar saves these with the time, after every result. A bar started
        again within SESSION_KEEP seconds carries on with them, so that a
        restart does not hide a loss limit that was reached; after a longer
        break a new session starts from zero.
        """
        saved = cfg.get("session")
        try:
            age = (now - datetime.fromisoformat(cfg.get("session_at"))).total_seconds()
            if 0 <= age < SESSION_KEEP and len(saved) == 2 and all(type(x) is int and x >= 0 for x in saved):
                return list(saved)
        except (TypeError, ValueError):
            pass
        return [0, 0]

    def _save_config(self) -> None:
        if not self.persist:
            return
        try:
            with open(CONFIG, "w", encoding="utf-8") as f:
                json.dump({"x": self.root.winfo_x(), "y": self.root.winfo_y(), "lang": self.lang.code,
                           "bankroll": self.bankroll, "pro": self.pro, "picks4": self.paper,
                           "payouts_seen": self.observed, "session": self.session,
                           "session_at": datetime.now().isoformat(timespec="seconds")}, f)
        except Exception:
            pass

    # ---- the player's chips and what the game pays ----------------------
    def bank(self) -> int:
        """The bankroll to size stakes from: read from the game if possible, else what was typed."""
        return self.bank_auto if self.bank_auto is not None else self.bankroll

    def _chips(self) -> tuple[int, int, int, int]:
        """The chips stakes are counted in: (value of one, how many of them are held,
        what the whole bankroll is worth in them, how many chips of any kind are held).

        A stake is made of whole chips, so the least that can be staked is the
        smallest chip the player holds: with a single 50K chip that is 50,000
        or nothing. While the tray is not being read (a typed bankroll) the
        game's smallest chip is assumed.
        """
        bank = self.bank()
        tray = self.tray
        if self.bank_auto and tray is not None and R.chips_value(tray) == self.bank_auto:
            unit, have = next((v, c) for c, v in zip(tray, R.CHIP_VALUES) if c > 0)
            return unit, have, bank // unit, sum(tray)
        worth = bank // CHIP_VALUE if bank else 0
        return CHIP_VALUE, worth, worth, worth

    def _update_payouts(self) -> None:
        """Use a payout that differs from the standard table only once it was seen twice, consistently."""
        def learned(kind: str, standard: float) -> float:
            seen = self.observed.get(kind, [])[-5:]
            if len(seen) >= 2 and max(seen) - min(seen) <= 0.02 * standard:
                return sum(seen) / len(seen)
            return standard

        self.pay = E.Payouts(straight=learned("straight", 36.0), dozen=learned("dozen", 3.0),
                             even=learned("even", 2.0))

    def _settle(self, chips_now: int) -> None:
        """A new betting phase began: work out what the last round returned."""
        rnd, self._round = self._round, None
        if rnd is None:
            return
        stake, returned = rnd["stake"], chips_now - rnd["left"]
        if stake <= 0 or returned < 0:           # no bet, or chips were exchanged in between
            return
        self.session[0] += stake
        self.session[1] += returned
        self._log(f"round: staked {stake}, returned {returned}, result {rnd['result']}")
        if stake == CHIP_VALUE and returned > 0:       # one chip on one spot: a clean reading of that bet's payout
            ratio = returned / stake
            kind = ("even" if 1.5 <= ratio < 2.6 else "dozen" if 2.6 <= ratio < 4.6
                    else "straight" if ratio >= 20 else None)
            if kind:
                self.observed[kind] = (self.observed[kind] + [round(ratio, 3)])[-20:]
                self._update_payouts()
        self._save_config()

    def _load_history(self) -> None:
        if not os.path.exists(HISTORY):
            return
        with open(HISTORY, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                try:
                    n = int(row["number"])
                    if row.get("break") == "1":
                        self.analyzer.mark_break()
                    self.analyzer.add(n)
                    self.meta.append((row.get("time", ""), row.get("source", "")))
                except (KeyError, ValueError):
                    continue
        # Where the timestamps settle it, they decide which results were consecutive.
        cadence = self._cadence()
        before = set(self.analyzer.breaks)
        if cadence:
            for i in range(1, len(self.meta)):
                gap = self._auto_gap(self.meta[i - 1], self.meta[i])
                if gap is None:
                    continue
                if self._in_step(gap, cadence):
                    self.analyzer.breaks.discard(i)
                else:
                    self.analyzer.breaks.add(i)
        if self.analyzer.breaks != before:
            self._save_history()
        self.analyzer.mark_break()      # unless timing shows otherwise, a new run starts fresh

    # ---- round timing --------------------------------------------------
    # The game runs its rounds on a fixed clock, so the time between two
    # recorded results tells whether a spin went by unrecorded in between.
    @staticmethod
    def _parse(stamp: str):
        try:
            return datetime.fromisoformat(stamp)
        except (TypeError, ValueError):
            return None

    def _auto_gap(self, a: tuple[str, str], b: tuple[str, str]) -> float | None:
        """Seconds between two results whose times are spin times (None otherwise)."""
        if a[1] not in TIMED or b[1] not in TIMED:
            return None
        ta, tb = self._parse(a[0]), self._parse(b[0])
        return (tb - ta).total_seconds() if ta and tb else None

    def _cadence(self, last: int | None = None) -> float | None:
        """Length of one round in seconds, learned from the history (None until known)."""
        meta = self.meta if last is None else self.meta[-last:]
        gaps = sorted(g for g in (self._auto_gap(a, b) for a, b in zip(meta, meta[1:]))
                      if g is not None and 10 < g < 180)
        return gaps[len(gaps) // 4] if len(gaps) >= 6 else None

    @staticmethod
    def _in_step(gap: float, cadence: float) -> bool:
        return 0.7 * cadence <= gap <= 1.35 * cadence

    def _sequence_live(self) -> bool:
        """True when the next result is expected to follow the last recorded one directly."""
        if self.gap_pending:
            return False
        if len(self.analyzer.results) not in self.analyzer.breaks:
            return True
        if not self.meta:
            return False
        # A break is pending (e.g. the bar was restarted), but the last result is
        # so recent that the round now running is still the very next one.
        cadence = self._cadence(last=60)
        last = self._parse(self.meta[-1][0]) if self.meta[-1][1] in TIMED else None
        return bool(cadence and last and (self._now() - last).total_seconds() <= 1.35 * cadence)

    def _now(self) -> datetime:
        return datetime.now()

    def _log(self, text: str) -> None:
        if not self.persist:
            return
        try:
            with open(EVENTS_LOG, "a", encoding="utf-8") as f:
                f.write(f"{datetime.now():%Y-%m-%d %H:%M:%S} {text}\n")
        except Exception:
            pass

    def _save_history(self) -> None:
        if not self.persist:
            return
        tmp = HISTORY + ".tmp"
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["time", "number", "source", "break"])
            for i, (n, (t, src)) in enumerate(zip(self.analyzer.results, self.meta)):
                w.writerow([t, n, src, int(i in self.analyzer.breaks)])
        os.replace(tmp, HISTORY)

    def _save_capture(self, img, tag: str) -> None:
        if not self.persist:
            return
        try:
            os.makedirs(CAPTURES, exist_ok=True)
            name = f"{datetime.now():%Y%m%d-%H%M%S}_{tag}.png"
            cv2.imwrite(os.path.join(CAPTURES, name), img)
            files = sorted(f for f in os.listdir(CAPTURES) if f.endswith(".png"))
            for old in files[:-MAX_CAPTURES]:
                os.remove(os.path.join(CAPTURES, old))
        except Exception:
            pass

    def _dump_missed(self, frames) -> None:
        if not self.persist or not frames:
            return
        try:
            os.makedirs(CAPTURES, exist_ok=True)
            if len([d for d in os.listdir(CAPTURES) if d.startswith("missed-")]) >= MAX_MISSED_DUMPS:
                return
            folder = os.path.join(CAPTURES, f"missed-{datetime.now():%Y%m%d-%H%M%S}")
            os.makedirs(folder, exist_ok=True)
            for i, frame in enumerate(frames):
                cv2.imwrite(os.path.join(folder, f"{i:02d}.png"), frame)
        except Exception:
            pass

    # ---- history changes ---------------------------------------------
    def add_result(self, n: int, source: str) -> None:
        now = self._now()
        stamp = (now.isoformat(timespec="seconds"), source)
        if source == "auto":
            cadence = self._cadence(last=60)
            gap = self._auto_gap(self.meta[-1], stamp) if self.meta else None
            if cadence and gap is not None:
                # One round after the previous result: nothing was skipped, even
                # if the game was out of view for part of the round.
                if self._in_step(gap, cadence):
                    self.analyzer.breaks.discard(len(self.analyzer.results))
                else:
                    self.analyzer.mark_break()
            elif self.gap_pending:
                self.analyzer.mark_break()
        self.gap_pending = False
        self.analyzer.add(n)
        self.meta.append(stamp)
        self._save_history()

    def undo(self) -> None:
        self._unscore()
        if self.analyzer.undo() is not None:
            self.meta.pop()
            self._save_history()
            self._save_config()
            self.notice = None
            self.refresh()

    def new_session(self) -> None:
        """Start counting the player's own wins and losses afresh.

        Only the session's accounting restarts (and with it the stop-loss and
        stop-win limits). The recorded results stay: they are what the
        analysis is made of, the wheel is the same from one session to the
        next, and a pattern can only show in many spins. To start the
        analysis itself from zero, close the bar and move history.csv away.
        """
        self.session = [0, 0]
        self.missed = 0
        self._log(f"new session: accounting restarted, {len(self.analyzer.results)} results kept")
        self._save_config()
        self.notice = ("session", "")
        self.refresh()
        self.root.after(6000, self._end_session_notice)

    def _end_session_notice(self) -> None:
        if self.notice is not None and self.notice[0] == "session":
            self.notice = None
            self.refresh()

    def manual_add(self, n: int) -> None:
        if self.gap_pending and self.missed:
            self.missed -= 1            # the unread spin is now accounted for
        self._score(n, self._offer)
        self.add_result(n, "manual")
        self._save_config()
        self.notice = None
        self.refresh()

    # ---- how the suggestions would have done ---------------------------
    def _score(self, n: int, offer: dict | None) -> None:
        """Book result n against what was shown before it.

        One unit on each pick of the grid, and one unit on the professional's
        bet on the spins where the professional called a bet at all.
        """
        delta = no_tally()
        bets = [(0, bet) for bet in (offer.get("out") or [])] if offer else []
        if offer and offer.get("num"):
            bets.append((3, offer["num"]))
        if offer and "pro" in offer:
            delta[6] += 1                           # a spin the professional judged
            if offer["pro"]:
                bets.append((7, offer["pro"]))
        for base, (members, returned) in bets:      # returned: total paid per unit when it wins
            win = n in members
            delta[base] += 1
            delta[base + 1] += int(win)
            delta[base + 2] += (returned - 1.0) if win else -1.0
        self._paper_log.append((offer, delta))
        self.paper = [a + b for a, b in zip(self.paper, delta)]

    def _unscore(self) -> dict | None:
        """Take back the last booking; returns the suggestion it was booked against."""
        if not self._paper_log:
            return None
        offer, delta = self._paper_log.pop()
        self.paper = [a - b for a, b in zip(self.paper, delta)]
        return offer

    # ---- events from the monitor -------------------------------------
    def handle(self, ev: tuple) -> bool:
        """Apply one monitor event; returns True when the display must be redrawn."""
        kind = ev[0]
        if kind == "status":
            self._status_key = (ev[1], ev[2] if len(ev) > 2 else None)
            self._apply_status()
            mode = self._status_key[1] or self._status_key[0]     # screen / background / hidden / paused
            if mode != self._last_mode:
                self._log(f"watching via {mode}" if self._status_key[1] else f"status {mode}")
            self._last_mode = mode
            return False
        if kind == "pathcheck":
            # While the game is on top, both ways of seeing it should agree.
            if self._path_checks < 12:
                self._path_checks += 1
                self._log(f"screen vs background view: mean pixel difference {ev[1]:.1f}")
            return False
        if kind == "betting":
            # Chips held at the start and at the end of betting give the stake.
            if ev[1]:
                rnd = self._round
                if (rnd is not None and rnd["result"] is None and not rnd["spun"]
                        and time.monotonic() - rnd["ended"] < RESUME_WITHIN):
                    # Back within seconds and no spin in between: the countdown only dropped
                    # out of sight for a moment, and the chips put down are still on the table.
                    self._phase_first, self._phase_last = rnd["first"], rnd["left"]
                    self._round = None
                    self._log("betting phase resumed (the countdown was out of sight for a moment)")
                else:
                    self._phase_first = self._phase_last = None
            elif ev[2] or self._phase_first is None or self._phase_last is None:
                self._round = None                       # the round was not watched to its end
            else:
                self._round = {"stake": self._phase_first - self._phase_last, "first": self._phase_first,
                               "left": self._phase_last, "result": None, "spun": False,
                               "ended": time.monotonic()}
            return False
        if kind == "tray":
            value = R.chips_value(ev[1])
            changed = False
            if self._phase_first is None:               # first look of this betting phase
                self._phase_first = value
                self._settle(value)
                changed = value != self.bank_auto or tuple(ev[1]) != self.tray
                self.bank_auto, self.tray = value, tuple(ev[1])
                self._log(f"chips at start of betting: {ev[1]} = {value}")
            self._phase_last = value
            return changed
        if self._round is not None:
            if kind in ("result", "correct"):
                self._round["result"] = ev[1]
            elif kind in ("unreadable", "missed"):       # a spin went by, though its result is not known
                self._round["spun"] = True
        if kind in ("result", "correct"):
            self._log(f"{kind} {ev[1]} conf={ev[2]:.3f} via {ev[4] if len(ev) > 4 else '?'}")
        elif kind == "missed":
            self._log("missed (a round ended with no result read)")
        else:
            self._log(" ".join(str(x) for x in ev[:2] if not hasattr(x, "shape")))

        if kind == "result":
            self._score(ev[1], self._offer)
            self.add_result(ev[1], "auto")
            self._save_capture(ev[3], f"n{ev[1]}")
            self._show_preview(ev[3])
            self._save_config()
            self.notice = None
        elif kind == "correct":
            offer = self._unscore()
            if self.analyzer.results:
                self.analyzer.undo()
                self.meta.pop()
            self._score(ev[1], offer)
            self.add_result(ev[1], "auto")
            self._save_capture(ev[3], f"n{ev[1]}_corrected")
            self._show_preview(ev[3])
            self._save_config()
        elif kind == "unreadable":
            self.gap_pending = True
            self.missed += 1
            self._save_capture(ev[3], "unreadable")
            self._show_preview(ev[3])
            self.notice = ("unreadable", "")
        elif kind == "missed":
            self.gap_pending = True
            self.missed += 1
            self._dump_missed(ev[1])
            self.notice = ("missed", "")
        elif kind == "break":
            self.analyzer.mark_break()
            return False
        elif kind == "error":
            self.notice = ("error", ev[1][:60])
        return True

    def _pump(self) -> None:
        changed = False
        try:
            while True:
                changed |= self.handle(self.events.get_nowait())
        except queue.Empty:
            pass
        if changed:
            self.refresh()
        self.root.after(100, self._pump)

    # ---- window behaviour ----------------------------------------------
    def _keep_on_top(self) -> None:
        try:
            if self._visible:
                self.root.attributes("-topmost", True)
                self.root.lift()
        except tk.TclError:
            return
        self.root.after(2000, self._keep_on_top)

    def _sync_visibility(self) -> None:
        """Show the bar only while the game or the bar itself is the active window.

        Watching goes on either way. While the game is not running the bar
        stays visible, so it can always be reached and closed.
        """
        try:
            fg = _user32.GetForegroundWindow()
            if fg:
                pid = wintypes.DWORD()
                _user32.GetWindowThreadProcessId(fg, ctypes.byref(pid))
                game = _user32.FindWindowW("UnityWndClass", R.GAME_TITLE)
                want = (not game or fg == game or pid.value == os.getpid()
                        or time.monotonic() < self._grace_until)
                self._away_ticks = 0 if want else self._away_ticks + 1
                show = want or self._away_ticks < 2          # ride out focus hand-overs
                if show != self._visible:
                    self._visible = show
                    _user32.ShowWindow(self._hwnd, 4 if show else 0)   # SW_SHOWNOACTIVATE / SW_HIDE
                    if show:
                        self.root.attributes("-topmost", True)
                    self._log("bar shown" if show else "bar hidden (game not active)")
            self.root.after(300, self._sync_visibility)
        except tk.TclError:
            return

    def _tend_background(self) -> None:
        """Keep the off-screen helper attached to the game window."""
        if self.background is None:
            return
        try:
            before = self.background.state
            self.background.ensure()
            if self.background.state != before:
                self._log(f"background view: {self.background.state}")
        except tk.TclError:
            return
        except Exception as exc:
            self._log(f"background view error: {exc!r}")
        self.root.after(1000, self._tend_background)

    def _check_overlap(self) -> None:
        """If our own window covers what is read from the screen, read the game
        through the background view instead."""
        try:
            x, y = self.root.winfo_rootx(), self.root.winfo_rooty()
            ww, wh = self.root.winfo_width(), self.root.winfo_height()
        except tk.TclError:
            return
        covered = any(not (x + ww <= left or x >= left + w or y + wh <= top or y >= top + h)
                      for left, top, w, h in R.needed_rects())
        if covered:
            self.monitor.blocked.set()
        else:
            self.monitor.blocked.clear()

    # ---- UI ----------------------------------------------------------
    def _build_ui(self) -> None:
        root = self.root = tk.Tk()
        root.title("Roulette Analyzer")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        # In self-test the window is all but invisible; its pictures are taken
        # from the window itself, not from the screen.
        root.attributes("-alpha", 0.02 if self.selftest else 0.94)
        root.configure(bg=BORDER)
        root.geometry(f"+{self._as_int(self.cfg.get('x', 10))}+{self._as_int(self.cfg.get('y', 6))}")
        self.bank_var = tk.StringVar(value=money(self.bankroll) if self.bankroll else "")
        self._small_font = tkfont.Font(root=root, font=F_SMALL)
        self.outer = None
        self._build_contents()
        root.update_idletasks()
        self._hwnd = _user32.GetAncestor(root.winfo_id(), 2)     # GA_ROOT

    def _build_contents(self) -> None:
        """(Re)build every widget in the current language and reading direction."""
        L = self.lang
        if self.outer is not None:
            self.outer.destroy()
        outer = self.outer = tk.Frame(self.root, bg=BG)
        outer.pack(padx=1, pady=1)
        bar = tk.Frame(outer, bg=BG)
        bar.pack(fill="x")

        # the suggestion, drawn on the side reading starts from
        self.sugg = tk.Canvas(bar, bg=BG, width=BOX_W, height=BOX_H, highlightthickness=0)
        self.sugg.pack(side=L.near, padx=10, pady=4)

        # last results
        self.chips = tk.Canvas(bar, bg=BG, width=N_CHIPS * 36 + 2, height=BOX_H, highlightthickness=0)
        self.chips.pack(side=L.near, padx=4)

        # buttons and status, on the far side
        ctl = tk.Frame(bar, bg=BG, width=CTL_W, height=BOX_H)
        ctl.pack(side=L.far, padx=8, pady=4)
        ctl.pack_propagate(False)
        btns = tk.Frame(ctl, bg=BG)
        btns.pack(anchor=L.far_anchor)
        self._button(btns, "✕", self.close).pack(side=L.far)
        self.toggle_btn = self._button(btns, "▴" if self.expanded else "▾", self.toggle_details)
        self.toggle_btn.pack(side=L.far, padx=4)
        self.pause_btn = self._button(btns, "▶" if self.paused else "⏸", self.toggle_pause)
        self.pause_btn.pack(side=L.far)
        self._button(btns, L("lang.button"), self.switch_language, wide=True).pack(side=L.far, padx=4)
        # PRO: the professional's call instead of the pick grid (lit while on)
        self.pro_btn = self._button(btns, "PRO", self.toggle_pro, wide=True)
        self.pro_btn.pack(side=L.far)
        self._light_pro_button()
        self.status = tk.Label(ctl, bg=BG, fg=MUTED, font=F_SMALL, anchor=L.far_anchor, text="…")
        self.status.pack(fill="x", pady=(6, 0))
        self.count = tk.Label(ctl, bg=BG, fg=MUTED, font=F_SMALL, anchor=L.far_anchor)
        self.count.pack(fill="x")
        # how the picks shown so far really did, next to what chance alone gives
        self.record = tk.Label(ctl, bg=BG, fg=MUTED, font=F_SMALL, anchor=L.far_anchor)
        self.record.pack(fill="x")
        # credit line: opens the author's page when clicked
        credit = tk.Label(ctl, bg=BG, fg=MUTED, font=F_SMALL, anchor=L.far_anchor, cursor="hand2",
                          text=CREDIT_TEXT)
        credit.pack(side="bottom", fill="x")
        credit.bind("<Button-1>", lambda _e: webbrowser.open(CREDIT_URL))
        credit.bind("<Enter>", lambda _e: credit.config(fg=TEXT, font=F_LINK))
        credit.bind("<Leave>", lambda _e: credit.config(fg=MUTED, font=F_SMALL))

        # details (shown on demand)
        d = self.details = tk.Frame(outer, bg=PANEL)

        def text_label(parent, font=F_BODY, fg=TEXT):
            # wrapped at the width of the bar, so a long line never widens the window
            return tk.Label(parent, bg=PANEL, fg=fg, font=font, anchor=L.anchor, justify=L.justify,
                            wraplength=DETAILS_W)

        self.stats = text_label(d)
        self.stats.pack(fill="x", padx=10, pady=(8, 6))
        self.strat_labels = []
        for font, fg in ((F_HEAD, AMBER), (F_BODY, TEXT), (F_HEAD, AMBER), (F_BODY, TEXT)):
            lab = text_label(d, font, fg)
            lab.pack(fill="x", padx=10)
            self.strat_labels.append(lab)
        bank = tk.Frame(d, bg=PANEL)
        bank.pack(fill="x", padx=10, pady=(6, 2))
        tk.Label(bank, bg=PANEL, fg=TEXT, font=F_HEAD, text=L.para(L("bank.label"))).pack(side=L.near)
        entry = tk.Entry(bank, textvariable=self.bank_var, width=16, font=F_BODY, justify="center",
                         bg=BG, fg=TEXT, insertbackground=TEXT, relief="flat",
                         highlightthickness=1, highlightbackground=BORDER, highlightcolor=AMBER)
        entry.pack(side=L.near, padx=8, ipady=2)
        entry.bind("<Button-1>", lambda e: e.widget.focus_force())
        entry.bind("<KeyRelease>", self._bankroll_typed)

        tk.Label(d, bg=PANEL, fg=MUTED, font=F_SMALL, anchor=L.anchor,
                 text=L.para(L("pad.label"))).pack(fill="x", padx=10, pady=(6, 0))
        padrow = tk.Frame(d, bg=PANEL)
        padrow.pack(fill="x", padx=10, pady=4)
        self.preview = tk.Label(padrow, bg=PANEL)
        self.preview.pack(side=L.far)
        pad = tk.Frame(padrow, bg=PANEL)
        pad.pack(side=L.near)
        for n in range(37):
            b = tk.Button(pad, text=str(n), width=3, font=F_SMALL, bd=0, relief="flat", cursor="hand2",
                          bg=CHIP[E.color_of(n)], fg="white", activebackground=BORDER, activeforeground="white",
                          command=lambda n=n: self.manual_add(n))
            b.grid(row=0 if n < 19 else 1, column=n if n < 19 else n - 18, padx=1, pady=1)
        actions = tk.Frame(d, bg=PANEL)
        actions.pack(fill="x", padx=10, pady=(4, 10))
        self._button(actions, L("btn.undo"), self.undo, wide=True).pack(side=L.near)
        self._button(actions, L("btn.new"), self.new_session, wide=True).pack(side=L.near, padx=8)
        if self.expanded:
            d.pack(fill="x")

        for w in (bar, self.sugg, self.chips, ctl, self.status, self.count, self.record):
            w.bind("<ButtonPress-1>", self._drag_start)
            w.bind("<B1-Motion>", self._drag_move)
            w.bind("<ButtonRelease-1>", self._drag_end)

    def _button(self, parent, text, command, wide=False):
        return tk.Button(parent, text=text, command=command, font=F_SMALL if wide else F_BODY, bd=0,
                         relief="flat", bg=BORDER, fg=TEXT, activebackground="#4a5060",
                         activeforeground=TEXT, cursor="hand2", padx=8 if wide else 6, pady=2 if wide else 0)

    def _drag_start(self, e) -> None:
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _drag_move(self, e) -> None:
        dx, dy = self._drag
        self.root.geometry(f"+{e.x_root - dx}+{e.y_root - dy}")

    def _drag_end(self, _e) -> None:
        self._save_config()
        self._check_overlap()

    def toggle_details(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.details.pack(fill="x")
        else:
            self.details.pack_forget()
        self.toggle_btn.config(text="▴" if self.expanded else "▾")
        self.root.after(150, self._check_overlap)

    def toggle_pause(self) -> None:
        self.paused = not self.paused
        if self.paused:
            self.monitor.active.clear()
        else:
            self.monitor.active.set()
        self.pause_btn.config(text="▶" if self.paused else "⏸")

    def _light_pro_button(self) -> None:
        on = self.pro
        self.pro_btn.config(bg=AMBER if on else BORDER, fg=BG if on else TEXT,
                            activebackground=AMBER if on else "#4a5060", activeforeground=BG if on else TEXT)

    def toggle_pro(self) -> None:
        self.pro = not self.pro
        self._light_pro_button()
        self.refresh()
        self._save_config()

    def switch_language(self) -> None:
        self.lang = Lang("en" if self.lang.rtl else "ar")
        self._build_contents()
        self._apply_status()
        if self._preview_src is not None:
            self._show_preview(self._preview_src)
        self.refresh()
        self._save_config()
        self.root.after(150, self._check_overlap)

    def _bankroll_typed(self, _e=None) -> None:
        digits = "".join(ch for ch in self.bank_var.get() if ch.isdigit())
        self.bankroll = int(digits[:15]) if digits else 0
        self._save_config()
        self.refresh()

    def _apply_status(self) -> None:
        if self._status_key is None:
            return
        state, source = self._status_key
        key = f"st.{state}.{source}" if source else f"st.{state}"
        self.status.config(text=self.lang.para(self.lang(key)), fg=STATUS_COLOR.get(state, GOOD))

    def _show_preview(self, img) -> None:
        try:
            self._preview_src = img
            small = cv2.resize(img, (56, 56), interpolation=cv2.INTER_AREA)
            ok, png = cv2.imencode(".png", small)
            if ok:
                self._preview_img = tk.PhotoImage(data=base64.b64encode(png.tobytes()))
                self.preview.config(image=self._preview_img)
        except Exception:
            pass

    def close(self) -> None:
        self._save_config()
        self.monitor.stopping.set()
        if self.background is not None:
            self.background.close()
        self.root.destroy()

    # ---- what the player sees ----------------------------------------
    def stake_line(self, level: int, best: E.Signal | None, pick: str = "", bet_numbers=(),
                   boxed: bool = True) -> str:
        """How much to stake, in chips: Smart Bankroll rules sized from the chips the player holds.

        Without evidence: one small unit per pick (1% of the bankroll, never
        less than one chip), and a plain warning when one chip is a large part
        of what the player holds. With a confirmed bet: half Kelly from the
        conservative edge, capped at 10%, spread over the bet's best numbers.
        Chips are the smallest ones the player holds (see _chips).
        boxed is False for a confirmed bet that has no box on the grid (one of
        the "2 to 1" rows): the line then names the bet itself.
        """
        L, bank = self.lang, self.bank()
        unit, have, chips, _held = self._chips()
        if level < E.CONFIRMED:
            if chips < 1:                           # no bankroll known, or one below the smallest chip
                return L("stake.min")
            if chips == 1:
                return L("stake.onechip", amount=L.tok(money(unit)))
            if chips < FEW_CHIPS:
                return L("stake.few", amount=L.tok(money(unit)), p=pct(unit / bank, 0))
            n = max(1, min(have, round(chips / 100)))
            return L("stake.unit", n=n, amount=L.tok(money(n * unit)))
        outside = best is not None and best.hyp.family == "outside"
        plan = self._plan(stake_percent(best, self.pay) if best is not None else 0, outside, bet_numbers)
        each = L.tok(money(plan["each"] * unit))                # what the chips on one spot come to
        if outside and not boxed:
            key = {"share": "pro.bet.share", "onechip": "pro.bet.onechip"}.get(plan["how"], "stake.row")
            return L(key, share=plan["share"], n=plan["each"], amount=each, pick=pick)
        if plan["how"] == "share":
            return L("stake.conf.nobank", share=plan["share"])
        if outside:
            if plan["how"] == "onechip":
                return L("stake.conf.onechip", pick=pick)
            return L("stake.conf.outside", n=plan["each"], amount=each, pick=pick)
        nums = plan["numbers"]
        if plan["how"] == "onechip":
            return L("stake.conf.onechip", pick=str(nums[0]))
        if len(nums) > 8:
            return L("stake.conf.many", n=plan["each"], amount=each, m=len(nums))
        return L("stake.conf.numbers", n=plan["each"], amount=each, numbers=L.numbers(nums))

    def _plan(self, share: int, outside: bool, bet_numbers=()) -> dict:
        """A bet with a proven edge, in chips: how much, and on which numbers for a numbers bet.

        share is the stake as a percentage of the bankroll (see kelly_percent).
        The least that can be staked is one chip, which for a small bankroll
        is more than that share; chips are the smallest ones the player holds
        (see _chips), and never more of them than are held. A numbers bet is
        spread over as many of its best numbers as the chips cover.

        how: "share" (bankroll unknown: only the percentage can be given),
             "onechip" (the bankroll is a single chip) or "chips".
        """
        bank = self.bank()
        unit, have, chips, _held = self._chips()
        share = max(share, 1)
        plan = {"how": "share", "share": share, "chips": chips, "each": 0, "staked": 0, "unit": unit,
                "numbers": [] if outside else sorted(bet_numbers)}
        if chips < 1:
            return plan
        total = max(1, min(have, chips * share // 100))         # chips to put down this spin
        if outside:
            plan.update(how="onechip" if chips <= 1 else "chips", each=total, staked=total)
            return plan
        count = max(1, min(len(bet_numbers), total))            # how many of the bet's numbers that covers
        each = max(1, total // count)
        nums = sorted(bet_numbers[:count])
        plan.update(how="onechip" if chips <= 1 and nums else "chips", each=each, staked=each * max(1, len(nums)),
                    numbers=nums)
        return plan

    def _record(self, sig: E.Signal) -> str:
        """How often a bet won, next to what a fair wheel would give."""
        expected = sig.trials * sig.fair_p
        return self.lang("of.expected", w=sig.wins, t=sig.trials,
                         e=f"{expected:.0f}" if expected >= 10 else f"{expected:.1f}")

    def _session_stop(self) -> tuple[str, str] | None:
        """The session limit that has been reached, if any: (what to tell the player, colour).

        Counted over the bets watched in this session, against the
        bankroll as it would be without them (so chips bought or cashed in
        between do not count as wins or losses).
        """
        L = self.lang
        staked, returned = self.session
        if self.bank_auto is None:                    # the chips are not being read: nothing to measure against
            return None
        net = returned - staked
        budget = self.bank_auto - net
        if staked and budget > 0:
            if net <= -STOP_LOSS * budget:
                return L("pro.stop.loss", x=L.tok(money(-net)), p=pct(-net / budget, 0)), WARN
            if net >= STOP_WIN * budget:
                return L("pro.stop.win", x=L.tok(money(net)), p=pct(net / budget, 0)), GOOD
        return None

    def _session_line(self, fun_pick: str) -> tuple[str, str]:
        """What to tell a player who has no edge to bet on: the session limits
        once one is reached, otherwise the least harmful way to play for fun."""
        L = self.lang
        stop = self._session_stop()
        if stop is not None:
            return stop
        if self.bank_auto == 0:
            return L("pro.broke"), WARN
        unit, _have, chips, _held = self._chips()
        if chips == 1:
            return L("pro.fun.one", amount=L.tok(money(unit))), AMBER
        return L("pro.fun", pick=fun_pick), MUTED

    def _pro_call(self, spins: int, best: E.Signal | None, held: E.Signal | None, picked: list,
                  rule: str | None, edges: dict) -> dict:
        """The one decision a professional would make for the coming spin.

        A professional bets only with a proven edge and sizes the bet from it:

          * no evidence          -> skip the spin: every bet loses the house edge;
          * a signal on watch    -> wait until it is confirmed (watching is free);
          * a confirmed pattern that cannot speak about this spin (it needs the
            previous result, which was not recorded) -> sit this spin out;
          * a confirmed edge, or the game paying more than a fair wheel costs
                                 -> bet half Kelly, capped at 10% of the bankroll.

        While there is nothing to bet on, the session limits are called out.

        best is the strongest evidence usable for this spin, held the strongest
        pattern that is not; picked are the four outside picks of the grid.
        Returns the state, the headline, three lines of (text, colour) and, for
        a bet, what it covers and returns per unit (for the running tally).
        """
        L = self.lang
        level = best.level if best is not None else E.NO_EVIDENCE
        fun_pick = L.bet(picked[0].hyp)             # the colour pick: an even-money bet swings least

        def what(sig: E.Signal) -> str:
            """The bet, named as the start of a sentence."""
            name = L.bet(sig.hyp) if sig.hyp.family == "outside" else L("pro.pattern")
            return name[:1].upper() + name[1:]

        state, tag, bet, share, why = "skip", "pro.tag.none", None, 0, ""
        target: E.Signal | None = None              # an outside bet; None means the numbers
        if level >= E.CONFIRMED:
            state, tag, share = "bet", "pro.tag.sure", stake_percent(best, self.pay)
            target = best if best.hyp.family == "outside" else None
            sure = best.ev_low > 0
            why = L("pro.bet.1" if sure else "pro.bet.1.est", what=what(best), count=self._record(best),
                    ev=pct(best.ev_low if sure else best.ev_hat))
        elif rule is not None:                      # profitable even on a fair wheel
            ratio = {"even": self.pay.even, "dozen": self.pay.dozen, "straight": self.pay.straight}[rule]
            state, tag, share = "bet", "pro.tag.rule", kelly_percent(edges[rule], ratio - 1.0)
            target = {"even": picked[0], "dozen": picked[3]}.get(rule)
            why = L("rule.line", r=f"{ratio:g}", kind=L(f"kind.{rule}"), ev=pct(edges[rule]))
        elif held is not None and held.level >= E.CONFIRMED:
            state, tag = "hold", "pro.tag.sure"
        elif level >= E.WATCH or held is not None:
            state, tag = "wait", "pro.tag.watch"

        if state == "bet":
            plan = self._plan(share, target is not None, self._bet_numbers)
            nums, how = plan["numbers"], plan["how"]
            pick = L.bet(target.hyp) if target is not None else L("pro.number", n=nums[0]) if len(nums) == 1 else ""
            if pick:
                head = (L("pro.bet.share", share=plan["share"], pick=pick) if how == "share" else
                        L("pro.bet.onechip", pick=pick) if how == "onechip" else
                        L("pro.bet.chips", n=plan["each"], pick=pick))
                second = L("pro.size", share=plan["share"])
            else:
                head = (L("pro.bet.share.each", share=plan["share"], m=len(nums)) if how == "share" else
                        L("pro.bet.each", n=plan["each"], m=len(nums)))
                second = (L("pro.numbers", numbers=L.numbers(nums)) if len(nums) <= PRO_LIST_MAX
                          else L("pro.numbers.details"))
            bank = L.tok(money(self.bank()))
            total = L.tok(money(plan["staked"] * plan["unit"]))
            if how == "share":
                third = (L("pro.broke"), WARN) if self.bank_auto == 0 else (L("pro.nobank"), MUTED)
            elif plan["chips"] <= 1:
                third = (L("pro.allin"), AMBER)
            elif plan["staked"] * 100 > 2 * plan["share"] * plan["chips"]:    # the chip size forces more than full Kelly
                third = (L("pro.over", total=total, amount=bank), AMBER)
            else:
                third = (L("pro.bank", amount=bank, staked=plan["staked"], total=total), MUTED)
            lines = [(why, TEXT), (second, TEXT if not pick else MUTED), third]
            if target is not None:
                bet = (target.hyp.members, target.hyp.total_return(self.pay))
            elif nums:
                bet = (frozenset(nums), self.pay.straight / len(nums))
            self._stake_numbers = nums
        elif state == "hold":
            head = L("pro.hold")
            lines = [(L("pro.hold.1"), TEXT), (L("pro.hold.2"), MUTED), self._session_line(fun_pick)]
        elif state == "wait":
            sig = best if level >= E.WATCH else held
            head = L("pro.wait")
            lines = [(L("pro.wait.1", what=what(sig), count=self._record(sig)), TEXT),
                     (L("pro.wait.2"), MUTED), self._session_line(fun_pick)]
        else:
            head = L("pro.skip")
            cost = max(0.0, -max(edges.values()))
            lead = strength(self._top.adj_e, L("evidence.huge")) if self._top is not None else "0"
            lines = [(L("pro.skip.1", n=spins), TEXT), (L("pro.skip.2", e=lead, edge=pct(cost)), MUTED),
                     self._session_line(fun_pick)]
        return {"state": state, "head": head, "tag": L(tag), "lines": lines, "bet": bet}

    def suggest(self, v: E.Verdict) -> dict:
        """What to show for the next spin.

        A grid of plain picks: colour, Even | Odd, 1-18 | 19-36,
        1st | 2nd | 3rd and three numbers. Everything is worked out for the
        coming spin, changes after every result, and hangs together:

          * every number gets a rating for the next spin (how often it has come
            up, and how far results tend to land from the one before);
          * the dozen whose three best numbers rate highest is picked, and those
            three numbers are the suggested numbers - so they all lie in the
            suggested dozen and half;
          * colour and Even | Odd are what most of the three numbers are.

        Where the statistics have real evidence for a bet (level WATCH or
        CONFIRMED), or the game's own payouts make a bet profitable, that bet is
        shown with a coloured frame and the rest is chosen to agree with it.
        How far the whole suggestion can be trusted is said in one word.
        """
        L = self.lang
        self._num_lead = None
        self._bet_numbers = []
        self._stake_numbers = []
        self._lean = (0.0, 0.0, 0.0)
        self._top = v.best
        n = v.spins
        if n == 0:
            return {"kind": "text", "title": L("wait.title"), "title_color": TEXT,
                    "lines": [(L("wait.l1"), TEXT), (L("wait.l2"), TEXT)], "offer": None}

        # Unread spins are not random gaps: if, say, only black results fail to
        # read, red would look favoured. Do not suggest anything on such data.
        if self.missed >= 3 and self.missed / (n + self.missed) > 0.03:
            return {"kind": "text", "title": L("bad.title"), "title_color": WARN,
                    "lines": [(L("bad.l1", k=self.missed), TEXT), (L("bad.l2"), TEXT)], "offer": None}

        # The previous result is used only when it is known to be the previous one.
        live = self._sequence_live()
        parts = self.analyzer.score_parts(use_sequence=live)
        self._lean = tuple(parts[k][0] for k in ("frequency", "distance", "gap"))
        scores = self.analyzer.next_scores(use_sequence=live)
        by_key = {s.hyp.key: s for s in v.outside}
        groups = [[by_key[k] for k in keys] for _cap, keys, _labels in OUTSIDE_PICKS]   # colour, parity, half, dozen
        choice: list = [None] * 4                         # index of the pick inside each group
        framed = [False] * 4                              # picked because of real evidence
        for g, sigs in enumerate(groups):
            top = max(range(len(sigs)), key=lambda i: sigs[i].log_e)
            if sigs[top].level >= E.WATCH:
                choice[g], framed[g] = top, True

        def side(g: int, pool) -> int:
            """The pick of group g that most of the numbers in pool are on."""
            sigs = groups[g]
            allowed = range(len(sigs))
            if g == 3 and choice[2] is not None:          # a dozen must fit the chosen half
                allowed = (0, 1) if choice[2] == 0 else (1, 2)
            for numbers_ in (pool, range(1, E.N_POCKETS)):
                for weigh in (lambda x: 1.0, lambda x: scores[x]):
                    totals = {i: sum(weigh(x) for x in numbers_ if x in sigs[i].hyp.members) for i in allowed}
                    best = max(totals.values())
                    winners = [i for i, t in totals.items() if t == best]
                    if len(winners) == 1:
                        return winners[0]
            return winners[0]

        # A number pattern with real evidence gives the numbers directly: its
        # three best for the grid, all of them (best first) for the stake.
        lead, num_level = None, E.NO_EVIDENCE
        held = None                   # the strongest pattern that cannot say anything about this spin
        cands = [s for s in v.signals
                 if s.hyp.family != "outside" and s.trials > 0 and s.level >= E.WATCH]
        for s in sorted(cands, key=lambda s: -s.adj_e):
            full = self.analyzer.numbers_for(s.hyp, next_follows=live)
            if not full:              # e.g. it needs the previous result, and that was not recorded
                held = held or s
            elif lead is None:
                lead, num_level = s, s.level
                self._num_lead = s
                self._bet_numbers = sorted(full, key=lambda x: -scores[x])
        if lead is not None:
            # Always three numbers on the grid: the bet's best, topped up with
            # the next most likely ones when the bet itself covers fewer.
            shown = self._bet_numbers[:3]
            shown += [x for x in sorted(range(E.N_POCKETS), key=lambda x: -scores[x])
                      if x not in shown][:3 - len(shown)]
            numbers = sorted(shown)
            for g in (0, 1, 2, 3):                        # the other picks describe those numbers
                if choice[g] is None:
                    choice[g] = side(g, numbers)
        else:
            # Numbers that agree with every pick that has real evidence...
            allowed = set(range(1, E.N_POCKETS))
            for g in sorted((g for g in range(4) if framed[g]), key=lambda g: -groups[g][choice[g]].log_e):
                members = groups[g][choice[g]].hyp.members
                if len(allowed & members) >= 3:
                    allowed &= members
            # ...then the dozen whose three best numbers rate highest.
            best = None
            for d, sig in enumerate(groups[3]):
                if choice[3] is not None and d != choice[3]:
                    continue
                region = sorted(allowed & sig.hyp.members, key=lambda x: -scores[x])
                if len(region) < 3:
                    continue
                value = (sum(scores[x] for x in region[:3]), sum(scores[x] for x in region))
                if best is None or value > best[0]:
                    best = (value, d, region[:3])
            if best is None:                              # cannot happen with 36 numbers, but stay safe
                best = (0, 0, sorted(range(1, E.N_POCKETS), key=lambda x: -scores[x])[:3])
            numbers = sorted(best[2])
            if choice[3] is None:
                choice[3] = best[1]
            if choice[2] is None:                         # 1st -> 1-18, 3rd -> 19-36, 2nd -> where most of them are
                choice[2] = side(2, numbers)
            for g in (0, 1):
                if choice[g] is None:
                    choice[g] = side(g, numbers)

        # Does the game itself pay enough to make a kind of bet profitable?
        edges = self.pay.rule_edges()
        rule = max(edges, key=edges.get)
        rule = rule if edges[rule] > 0.0005 else None
        rule_cells = {"even": (0, 1, 2), "dozen": (3,), "straight": ()}.get(rule, ())

        cells, picked = [], []
        for g, (caption, keys, labels) in enumerate(OUTSIDE_PICKS):
            if labels is None:                            # the colour group
                caption, labels = L("cap.color"), (L("pick.red"), L("pick.black"))
            s = groups[g][choice[g]]
            level = E.CONFIRMED if g in rule_cells else s.level if framed[g] else E.NO_EVIDENCE
            cell = {"cap": caption, "text": labels[choice[g]], "fill": CELL, "fg": "white", "level": level}
            if g == 0:
                cell["fill"] = CHIP["red" if choice[g] == 0 else "black"]
            cells.append(cell)
            picked.append(s)
        if rule == "straight":
            num_level = E.CONFIRMED
            if not self._bet_numbers:
                self._bet_numbers = sorted(range(E.N_POCKETS), key=lambda x: -scores[x])

        evidence = [s for g, s in enumerate(picked) if framed[g]] + ([lead] if lead is not None else [])
        # The three "2 to 1" rows have no box on the grid, but they are tested like every other bet.
        row = max((s for s in v.outside if s.hyp.key.startswith("col")), key=lambda s: s.adj_e, default=None)
        if row is not None and row.level >= E.WATCH:
            evidence.append(row)
        best_sig = max(evidence, key=lambda s: s.adj_e) if evidence else None
        level = best_sig.level if best_sig is not None else E.NO_EVIDENCE
        pick_text, boxed = "", row is None or best_sig is not row
        if best_sig is not None and best_sig.hyp.family == "outside":
            pick_text = cells[picked.index(best_sig)]["text"] if boxed else L.bet(best_sig.hyp)
        pro = self._pro_call(n, best_sig, held, picked, rule, edges)
        offer = {"out": [(s.hyp.members, s.hyp.total_return(self.pay)) for s in picked],
                 "num": (frozenset(numbers), self.pay.straight / len(numbers)), "pro": pro["bet"]}
        out = {"kind": "grid", "title": L("grid.title"), "title_color": TEXT, "level": level,
               "cells": cells, "numbers": numbers, "num_level": num_level, "pro": pro, "stake_color": MUTED,
               "stake": self.stake_line(level, best_sig, pick_text, self._bet_numbers, boxed), "offer": offer}
        if rule is not None:
            ratio = {"even": self.pay.even, "dozen": self.pay.dozen, "straight": self.pay.straight}[rule]
            out.update(level=E.CONFIRMED, title=L("rule.title"), title_color=GOOD,
                       stake=L("rule.line", r=f"{ratio:g}", kind=L(f"kind.{rule}"), ev=pct(edges[rule])))
        # How far the picks can be trusted, in a word. With nothing on watch and
        # no ingredient of the rating leaning anywhere, they are a random choice.
        out["conf"] = CONFIDENCE[out["level"]]
        if out["level"] < E.WATCH and max(self._lean) < LEAN_MIN:
            out["conf"] = ("conf.none", MUTED)
        # With nothing proven to bet on, a session limit that has been reached comes first.
        if out["level"] < E.CONFIRMED:
            stop = self._session_stop()
            if stop is not None:
                out.update(stake=stop[0], stake_color=stop[1])
            elif self.bank_auto == 0:
                out.update(stake=L("pro.broke"), stake_color=WARN)
        return out

    def _draw_suggestion(self, s: dict) -> None:
        L, c = self.lang, self.sugg
        c.delete("all")
        near = BOX_W - 4 if L.rtl else 4
        far = 4 if L.rtl else BOX_W - 4
        if s["kind"] == "grid" and self.pro:
            # PRO mode: one decision with a traffic light, and the reasons under it.
            p = s["pro"]
            light = PRO_LIGHT[p["state"]]
            c.create_text(near, 10, text=L.para(L("pro.title")), anchor=L.anchor, fill=MUTED, font=F_SMALL)
            c.create_text(far, 10, text=L.para(p["tag"]), anchor=L.far_anchor, fill=light, font=F_SMALL)
            x0 = near - 14 if L.rtl else near
            c.create_oval(x0, 27, x0 + 14, 41, fill=light, outline="")
            c.create_text(near - 22 if L.rtl else near + 22, 34, text=L.para(p["head"]), anchor=L.anchor,
                          fill=PRO_HEAD[p["state"]], font=F_CALL)
            for y, font, (text, color) in zip((59, 78, 97), (F_BODY, F_SMALL, F_SMALL), p["lines"]):
                c.create_text(near, y, text=L.para(text), anchor=L.anchor, fill=color, font=font)
            return
        c.create_text(near, 13, text=L.para(s["title"]), anchor=L.anchor, fill=s["title_color"], font=F_TITLE)
        if s["kind"] == "text":
            for i, (text, color) in enumerate(s["lines"]):
                c.create_text(near, 44 + i * 22, text=L.para(text), anchor=L.anchor, fill=color, font=F_BODY)
            return
        key, color = s["conf"]
        c.create_text(far, 13, text=L.para(L(key)), anchor=L.far_anchor, fill=color, font=F_HEAD)

        def frame(level: int) -> dict:
            return {"outline": LEVEL_EDGE[level], "width": 2 if level >= E.WATCH else 1}

        x = near
        for cell, w in zip(s["cells"], CELL_WIDTHS):
            x0, x1 = (x - w, x) if L.rtl else (x, x + w)
            mid = (x0 + x1) / 2
            c.create_text(mid, 38, text=cell["cap"], fill=MUTED, font=F_SMALL)
            c.create_rectangle(x0, 49, x1, 79, fill=cell["fill"], **frame(cell["level"]))
            c.create_text(mid, 64, text=cell["text"], fill=cell["fg"], font=F_CHIP)
            x += -(w + 8) if L.rtl else (w + 8)
        w = 3 * 34 + 2 * 4
        x0 = x - w if L.rtl else x
        c.create_text(x0 + w / 2, 38, text=L("cap.numbers"), fill=MUTED, font=F_SMALL)
        for i, num in enumerate(s["numbers"]):
            left = x0 + i * 38
            c.create_rectangle(left, 49, left + 34, 79, fill=CHIP[E.color_of(num)], **frame(s["num_level"]))
            c.create_text(left + 17, 64, text=str(num), fill="white", font=F_CHIP)
        c.create_text(near, 96, text=L.para(s["stake"]), anchor=L.anchor, fill=s["stake_color"], font=F_SMALL)

    def _details_text(self, v: E.Verdict) -> str:
        L = self.lang
        d = self.analyzer.describe()
        if not d["spins"]:
            return L("stats.empty")
        lines = [
            L("stats.colors", r=pct(d["red"]), b=pct(d["black"]), z=pct(d["zero"])),
            L("stats.even", odd=L.tok("Odd"), o=pct(d["odd"]), even=L.tok("Even"), e=pct(d["even"]),
              low=L.tok("1-18"), lo=pct(d["low"]), high=L.tok("19-36"), hi=pct(d["high"])),
            L("stats.dozens", d1=L.tok("1st 12"), a=pct(d["dozen1"], 0), d2=L.tok("2nd 12"), b=pct(d["dozen2"], 0),
              d3=L.tok("3rd 12"), c=pct(d["dozen3"], 0), two=L.tok("2to1"),
              x=pct(d["col1"], 0), y=pct(d["col2"], 0), z=pct(d["col3"], 0)),
            L("stats.hot", items=" · ".join(f"{x} ({k})" for x, k in d["hot"])),
            L("stats.cold", items=" · ".join(f"{x} ({k})" for x, k in d["cold"])),
        ]
        lines.append(L("stats.how"))
        num = self._num_lead
        if num is not None:             # the numbers come from a pattern with real evidence
            lines.append(L("stats.why", reason=L.why(num.hyp, self._record(num))))
        elif max(self._lean) < LEAN_MIN:
            lines.append(L("stats.lean.none"))
        if num is not None or max(self._lean) >= LEAN_MIN:
            lines.append(L("stats.lean", **{k: f"{w:.2f}" for k, w in zip("fdg", self._lean)}))
        # the strongest candidate of all, however weak: how far it is from being a bet
        top = v.best
        if top is not None and top.trials and top is not num:
            reason = (L("why.outside", bet=L.bet(top.hyp), count=self._record(top))
                      if top.hyp.family == "outside" else L.why(top.hyp, self._record(top)))
            lines.append(L("stats.lead", reason=reason, e=strength(top.adj_e, L("evidence.huge"))))
        # every number the stake goes on (else every number of the framed pattern)
        listed = (self._stake_numbers if len(self._stake_numbers) > 3
                  else self._bet_numbers if num is not None else [])
        if len(listed) > 3:
            lines.append(L("stats.betlist", numbers=L.numbers(sorted(listed))))

        def net(x: float) -> str:
            if abs(x) < 0.05:
                return L("paper.flat")
            return L("paper.up" if x > 0 else "paper.down", x=f"{abs(x):.1f}")

        ob, ow, onet, nb, nw, nnet, judged, called, won, pnet = self.paper
        if ob or nb:
            lines.append(L("stats.paper", ow=ow, ob=ob, onet=net(onet), nw=nw, nb=nb, nnet=net(nnet)))
        if called:
            lines.append(L("stats.pro", n=judged, b=called, w=won, net=net(pnet)))
        elif judged:
            lines.append(L("stats.pro.none", n=judged))

        # the player's chips and what the game pays, as read from the game
        if self.bank_auto is not None:
            lines.append(L("stats.bank", amount=L.tok(money(self.bank_auto)), chips=self._chips()[3]))
        if self.session[0]:
            staked, returned = self.session
            lines.append(L("stats.session", staked=L.tok(money(staked)), returned=L.tok(money(returned)),
                           net=L("net.up" if returned >= staked else "net.down",
                                 x=L.tok(money(abs(returned - staked))))))

        def paid(kind: str, standard: float) -> str:
            seen = self.observed.get(kind, [])
            value = getattr(self.pay, kind)
            return L("pay.seen", r=f"{value:g}", n=len(seen)) if seen else L("pay.assumed", r=f"{standard:g}")

        lines.append(L("stats.pay", s=paid("straight", 36), d=paid("dozen", 3), e=paid("even", 2)))
        lines.append(L("stats.progress", n=d["spins"]))
        lines.append(L("stats.conf"))
        lines.append(L("stats.note"))
        return "\n".join(lines)

    def refresh(self) -> None:
        L = self.lang
        v = self.analyzer.verdict(self.pay)
        s = self.suggest(v)
        self._offer = s["offer"]
        if self.notice is not None:
            kind, extra = self.notice
            warn = WARN if kind == "error" else GOOD if kind == "session" else AMBER
            second = extra if kind == "error" else L(f"note.{kind}.2")
            s = {"kind": "text", "title": L(f"note.{kind}.1"), "title_color": warn, "lines": [(second, warn)]}
        self._draw_suggestion(s)

        # last results, newest on the side reading starts from
        c = self.chips
        c.delete("all")
        width = N_CHIPS * 36
        c.create_text(width if L.rtl else 2, 12, text=L.para(L("chips")), anchor=L.anchor,
                      fill=MUTED, font=F_SMALL)
        for i, num in enumerate(self.analyzer.results[-N_CHIPS:][::-1]):
            x0 = width - i * 36 - 32 if L.rtl else 2 + i * 36
            newest = i == 0
            c.create_rectangle(x0, 34, x0 + 32, 66, fill=CHIP[E.color_of(num)],
                               outline="#ffffff" if newest else BORDER, width=2 if newest else 1)
            c.create_text(x0 + 16, 50, text=str(num), fill="white", font=F_CHIP)

        extra = L("count.unread", k=self.missed) if self.missed else ""
        self.count.config(text=L.para(L("count", n=v.spins) + extra))
        # The outside picks shown so far against what chance alone wins: three
        # even-money picks (18 numbers of 37) and a dozen (12 of 37) each spin.
        played, won = self.paper[0], self.paper[1]
        chance = (3 * 18 + 12) / (4 * E.N_POCKETS)
        record = L.para(L("record", w=won, b=played, e=f"{played * chance:.0f}")) if played else ""
        if self._small_font.measure(record) > CTL_W:         # large counts: the rates say the same in less room
            record = L.para(L("record.rate", w=pct(won / played), e=pct(chance)))
        self.record.config(text=record)

        self.stats.config(text=L.para(self._details_text(v), wrap=True))
        bank = self.bank()
        rules = (L("strat.bank.2", unit=L.tok(money(bank / 100)), loss=L.tok(money(bank * 0.2)),
                   gain=L.tok(money(bank * 0.3))) if bank else L("strat.bank.2.nobank"))
        texts = [L("strat.wheel.head"), L("strat.wheel.1") + "\n" + L("strat.wheel.2"),
                 L("strat.bank.head"), L("strat.bank.1") + "\n" + rules + "\n" + L("strat.same")]
        for lab, text in zip(self.strat_labels, texts):
            lab.config(text=L.para(text, wrap=True))

    # ---- self test (renders the bar with sample data and saves pictures) --
    def run_selftest(self) -> None:
        import random

        out = self.selftest
        rnd = random.Random(5)
        stages = []
        self.root.geometry("+40+300")

        def shot(name):
            self.refresh()
            self.root.update_idletasks()
            self.root.update()
            time.sleep(0.2)
            self.root.update()
            w, h = self.root.winfo_width(), self.root.winfo_height()
            img = B.print_window(self._hwnd, w, h)
            if img is not None:
                cv2.imwrite(os.path.join(out, name), img)
            stages.append(f"{name} {w}x{h}{'' if img is not None else ' (not captured)'}")

        def real_session():
            self.analyzer.clear()
            for n in (14, 21, 26, 30, 33, 12, 4, 24, 35, 27, 1, 7, 31, 18, 19):
                self.analyzer.add(n)
            self.analyzer.breaks.update({2, 3})

        os.makedirs(out, exist_ok=True)
        if not self.lang.rtl:
            self.switch_language()
        if self.pro:
            self.toggle_pro()
        self.paper = no_tally()
        self.bankroll = 0
        self.bank_var.set("")
        shot("01_ar_empty.png")
        real_session()
        self.handle(("status", "betting", "background"))
        shot("02_ar_real15_no_bankroll.png")
        self.bank_auto = 1000                      # a single 1K chip read from the game's tray
        self.session = [3000, 2000]
        self.observed["even"] = [2.0]
        self._update_payouts()
        shot("02b_ar_one_chip.png")
        self.toggle_details()
        shot("02c_ar_one_chip_details.png")
        self.toggle_details()
        self.bank_auto = None
        self.bankroll = 850000
        self.bank_var.set("850,000")
        sample = [56, 24, -4.0, 14, 1, -2.0, 14, 0, 0, 0.0]     # a record that fits 14 scored spins
        self.paper = list(sample)
        shot("03_ar_real15_bankroll.png")
        self.toggle_details()
        shot("04_ar_details.png")
        self.switch_language()
        shot("05_en_details.png")
        self.toggle_details()
        shot("06_en_real15.png")
        # the least that can be staked is the smallest chip really held
        kept, self.session = self.session, [0, 0]
        self.tray, self.bank_auto = (0, 0, 0, 1, 0), 50_000        # one 50K chip: staking it is staking everything
        shot("06e_en_one_big_chip.png")
        self.tray, self.bank_auto = (3, 0, 0, 0, 0), 3000          # three 1K chips: one is a third of them
        shot("06f_en_few_chips.png")
        self.switch_language()
        shot("06g_ar_few_chips.png")
        self.tray, self.bank_auto = (0, 0, 0, 1, 0), 50_000
        shot("06h_ar_one_big_chip.png")
        self.switch_language()
        self.tray, self.session = None, kept
        # down 4,000 of the 10,000 brought to the table: the stop-loss replaces the stake line
        self.bank_auto, self.session = 6000, [5000, 1000]
        shot("06b_en_stop_loss.png")
        self.switch_language()
        shot("06c_ar_stop_loss.png")
        self.bank_auto, self.session = 0, [0, 0]
        shot("06d_ar_no_chips.png")
        self.switch_language()
        self.bank_auto = None
        self.paper = no_tally()
        # a perfectly even history: nothing leans anywhere
        self.analyzer.clear()
        even = [n for n in range(37) for _ in range(40)]
        rnd.shuffle(even)
        for n in even:
            self.analyzer.add(n)
        self.handle(("status", "watching", "screen"))
        shot("07_en_no_pattern.png")
        self.switch_language()
        shot("08_ar_no_pattern.png")
        # a wheel whose result lands ~12 pockets after the previous one
        self.analyzer.clear()
        pos = 0
        seen = set()
        for i in range(120):
            pos = (pos + 12 + rnd.choice([-4, -3, -2, -1, 0, 0, 1, 2, 3, 4, 9, -9, 15])) % 37
            self.analyzer.add(E.WHEEL[pos])
            level = self.analyzer.verdict().level
            if level in (E.WATCH, E.CONFIRMED) and level not in seen:
                seen.add(level)
                shot(f"{9 if level == E.WATCH else 10:02d}_ar_level{level}_after_{i + 1}_spins.png")
                if level == E.CONFIRMED:
                    self.switch_language()
                    shot("11_en_confirmed.png")
                    self.switch_language()
        # a wheel that favours red
        self.analyzer.clear()
        for _ in range(900):
            n = rnd.randrange(37)
            if E.color_of(n) == "black" and rnd.random() < 0.35:
                n = rnd.choice(sorted(E.RED))
            self.analyzer.add(n)
        shot("12_ar_red_biased.png")
        self.missed = 1
        self.notice = ("missed", "")
        self.handle(("status", "hidden", None))
        shot("13_ar_notice.png")
        self.missed = 0
        self.notice = ("session", "")              # what the "New session" button shows for a few seconds
        shot("13b_ar_new_session.png")
        self.switch_language()
        shot("13c_en_new_session.png")
        self.switch_language()
        self.notice = None
        self.handle(("status", "betting", "screen"))

        # PRO mode: the professional's call in each of its states, in both languages
        def both(name):
            for code in ("ar", "en"):
                if self.lang.code != code:
                    self.switch_language()
                shot(f"{name}_{code}.png")

        red_heavy = list(self.analyzer.results)
        self.toggle_pro()
        self.session = [0, 0]
        self.bank_var.set("")
        self.bankroll, self.bank_auto = 0, 200_000
        both("20_pro_bet_outside")                 # a confirmed colour bias, 200 chips
        self.tray, self.bank_auto = (3, 2, 1, 0, 0), 38_000        # mixed chips: the stake is in the smallest held
        both("20b_pro_bet_mixed_chips")
        self.tray, self.bank_auto = (0, 0, 0, 2, 0), 100_000       # two 50K chips: one is far above the safe size
        both("20c_pro_bet_big_chips")
        self.tray = None
        self.bank_auto = 1000
        both("21_pro_bet_one_chip")
        self.bank_auto = None
        both("22_pro_bet_no_bankroll")
        real_session()                             # nothing to bet on
        self.paper = list(sample)
        self.bank_auto = 50_000
        both("23_pro_skip")
        self.bank_auto = 1000
        both("23_pro_skip_one_chip")
        self.bank_auto, self.session = 6000, [5000, 1000]
        both("24_pro_skip_stop_loss")
        self.bank_auto, self.session = 9000, [3000, 7000]
        both("25_pro_skip_stop_win")
        self.bank_auto, self.session = 0, [0, 0]
        both("26_pro_skip_no_chips")
        self.paper = no_tally()
        # the 12-pocket habit again: on watch, then confirmed
        self.bank_auto = 200_000
        self.analyzer.clear()
        pos = 0
        seen = set()
        for i in range(120):
            pos = (pos + 12 + rnd.choice([-4, -3, -2, -1, 0, 0, 1, 2, 3, 4, 9, -9, 15])) % 37
            self.analyzer.add(E.WHEEL[pos])
            level = self.analyzer.verdict().level
            if level in (E.WATCH, E.CONFIRMED) and level not in seen:
                seen.add(level)
                both("27_pro_wait" if level == E.WATCH else "28_pro_bet_numbers")
            if level == E.CONFIRMED:
                break
        self.bank_auto = 4000
        both("29_pro_bet_numbers_few_chips")
        self.bank_auto = 200_000
        self.gap_pending = True                    # the previous result was not recorded
        both("30_pro_hold")
        self.gap_pending = False
        self.observed["straight"] = [38.0, 38.0]   # the game paying more than a fair wheel costs
        self._update_payouts()
        real_session()
        both("31_pro_bet_payout_rule")
        self.observed["straight"] = []
        self._update_payouts()
        self.analyzer.clear()
        for n in red_heavy:
            self.analyzer.add(n)
        self.paper = [3600, 1810, -40.0, 900, 70, -60.0, 900, 310, 190, 70.0]
        self.toggle_details()
        both("32_pro_details")
        self.toggle_details()
        # a wheel that favours the bottom "2 to 1" row, a bet with no box on the grid
        self.analyzer.clear()
        bottom = sorted(range(1, 37, 3))
        for _ in range(700):
            self.analyzer.add(rnd.choice(bottom) if rnd.random() < 0.25 else rnd.randrange(37))
        self.paper = no_tally()
        both("33_pro_bet_row")
        self.toggle_pro()
        both("34_grid_bet_row")
        print("selftest:", "; ".join(stages))
        self.root.destroy()


def log_error(text: str) -> None:
    try:
        with open(os.path.join(HERE, "error.log"), "a", encoding="utf-8") as f:
            f.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S} ---\n{text}\n")
    except Exception:
        pass


def main() -> None:
    import traceback

    selftest = None
    if "--selftest" in sys.argv:
        selftest = sys.argv[sys.argv.index("--selftest") + 1]
    else:
        # Two copies would both write every result into the same history.
        ctypes.windll.kernel32.CreateMutexW(None, False, "RobRunRouletteAnalyzer")
        if ctypes.windll.kernel32.GetLastError() == 183:      # ERROR_ALREADY_EXISTS
            return
    app = App(selftest)
    app.root.report_callback_exception = lambda *exc: log_error("".join(traceback.format_exception(*exc)))
    if selftest:
        app.root.after(300, app.run_selftest)
    app.root.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        log_error(traceback.format_exception_only(*sys.exc_info()[:2])[-1] + traceback.format_exc())
        raise
