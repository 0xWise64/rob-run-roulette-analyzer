"""Roulette statistics engine (European single-zero wheel).

The engine answers one question honestly: "is there a bet with a positive
expected value, given the spins seen so far?"

It tests two kinds of pattern:

  * marginal bias  - a number, a 3-pocket wheel sector or an outside bet that
                     comes up more often than its payout justifies;
  * sequence bias  - the result landing a preferred distance (in wheel
                     pockets) away from the previous result, which is what a
                     sloppy physics simulation produces.

Every candidate bet is tested with an anytime-valid test (a mixture
likelihood-ratio "e-process"). Its guarantee holds no matter how often the
result is looked at: on a wheel with no profitable bet, the chance that ANY
candidate is EVER reported as confirmed is at most ALPHA.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

WHEEL = [0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10,
         5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26]
N_POCKETS = len(WHEEL)                       # 37
POS = {n: i for i, n in enumerate(WHEEL)}    # number -> position on the wheel
RED = frozenset({1, 3, 5, 7, 9, 12, 14, 16, 18, 19, 21, 23, 25, 27, 30, 32, 34, 36})
BLACK = frozenset(set(range(1, 37)) - RED)

ALPHA = 0.01          # lifetime false-alarm budget shared by all candidate bets
SECTOR_HALF = 1       # a "sector" is a pocket with its neighbour on each side: 3 numbers,
                      # which is exactly what the bar suggests as "numbers"
# Alternatives the test mixes over, as shifts of the win probability in
# log-odds: from a +5% relative edge up to a near-deterministic wheel.
_LOGIT_SHIFTS = (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2)
FAIR_EV = -1.0 / N_POCKETS   # -2.70% on every standard bet
# Pseudo-counts that pull next_scores() towards "all numbers equally likely".
PRIOR_NUMBER = 4.0           # per number
PRIOR_OFFSET = 1.0           # per wheel distance


def color_of(n: int) -> str:
    if n == 0:
        return "green"
    return "red" if n in RED else "black"


def sector(center_pos: int) -> list[int]:
    """Wheel positions of the sector centred on a wheel position."""
    return [(center_pos + j) % N_POCKETS for j in range(-SECTOR_HALF, SECTOR_HALF + 1)]


@dataclass(frozen=True)
class Hypothesis:
    key: str
    family: str            # number | sector | outside | offset | offset_sector
    label: str             # plain description for logs (display names live in texts.py)
    members: frozenset     # numbers (marginal families) or wheel offsets (offset families)
    sequential: bool       # True when it is about the distance from the last result
    anchor: int = -1       # the number, sector centre or offset it is built around

    @property
    def k(self) -> int:
        return len(self.members)

    @property
    def breakeven(self) -> float:
        # Every standard roulette bet covering k numbers returns 36/k per unit.
        return self.k / 36.0


def _build_hypotheses() -> list[Hypothesis]:
    hyps: list[Hypothesis] = []
    for n in range(N_POCKETS):
        hyps.append(Hypothesis(f"n{n}", "number", f"number {n}", frozenset({n}), False, n))
    for n in range(N_POCKETS):
        nums = frozenset(WHEEL[p] for p in sector(POS[n]))
        hyps.append(Hypothesis(f"s{n}", "sector", f"wheel sector around {n}", nums, False, n))
    # Outside bets, as printed on the table. col1/col2/col3 are the "2 to 1"
    # rows: bottom (1, 4 .. 34), middle (2, 5 .. 35) and top (3, 6 .. 36).
    outside = {
        "red": RED,
        "black": BLACK,
        "odd": frozenset(range(1, 37, 2)),
        "even": frozenset(range(2, 37, 2)),
        "low": frozenset(range(1, 19)),
        "high": frozenset(range(19, 37)),
        "dozen1": frozenset(range(1, 13)),
        "dozen2": frozenset(range(13, 25)),
        "dozen3": frozenset(range(25, 37)),
        "col1": frozenset(range(1, 37, 3)),
        "col2": frozenset(range(2, 37, 3)),
        "col3": frozenset(range(3, 37, 3)),
    }
    for key, nums in outside.items():
        hyps.append(Hypothesis(key, "outside", key, frozenset(nums), False))
    for d in range(N_POCKETS):
        hyps.append(Hypothesis(f"o{d}", "offset", f"{d} pockets after the previous result",
                               frozenset({d}), True, d))
    for d in range(N_POCKETS):
        hyps.append(Hypothesis(f"os{d}", "offset_sector", f"about {d} pockets after the previous result",
                               frozenset(sector(d)), True, d))
    return hyps


HYPOTHESES = _build_hypotheses()
N_HYPOTHESES = len(HYPOTHESES)


def _logit(p: float) -> float:
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def log_evalue(wins: int, trials: int, breakeven: float) -> float:
    """log of the mixture likelihood ratio against "win probability <= breakeven".

    For any true win probability at or below break-even this process is a
    non-negative supermartingale starting at 1, so by Ville's inequality it
    exceeds 1/a at any time with probability at most a.
    """
    if trials <= 0:
        return 0.0
    base = _logit(breakeven)
    terms = []
    for shift in _LOGIT_SHIFTS:
        p = _sigmoid(base + shift)
        terms.append(wins * math.log(p / breakeven)
                     + (trials - wins) * math.log((1.0 - p) / (1.0 - breakeven)))
    top = max(terms)
    return top + math.log(sum(math.exp(t - top) for t in terms)) - math.log(len(terms))


def wilson_lower(wins: int, trials: int, z: float = 1.96) -> float:
    if trials <= 0:
        return 0.0
    p = wins / trials
    denom = 1.0 + z * z / trials
    centre = p + z * z / (2 * trials)
    spread = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials))
    return max(0.0, (centre - spread) / denom)


# Evidence levels
NO_EVIDENCE, WEAK, WATCH, CONFIRMED = 0, 1, 2, 3


def level_of(adj_e: float) -> int:
    """Evidence level of one candidate from its multiplicity-adjusted e-value."""
    need = 1.0 / ALPHA
    if adj_e >= need:
        return CONFIRMED
    if adj_e >= need / 10.0:
        return WATCH
    if adj_e >= 1.0:
        return WEAK
    return NO_EVIDENCE


@dataclass
class Signal:
    hyp: Hypothesis
    wins: int
    trials: int
    log_e: float
    adj_e: float              # e-value divided by the number of candidates
    p_hat: float
    ev_hat: float             # expected value per unit staked at the observed rate
    ev_low: float             # same, at a conservative lower bound of the rate
    numbers_now: list = field(default_factory=list)   # what to cover on the next spin

    @property
    def fair_p(self) -> float:
        return self.hyp.k / N_POCKETS

    @property
    def level(self) -> int:
        return level_of(self.adj_e)


@dataclass
class Verdict:
    level: int
    spins: int
    best: Signal | None       # strongest candidate, whatever its level
    meter: float              # 0..1, reaches 1 exactly when a bet is confirmed
    outside: list = field(default_factory=list)   # the 12 outside bets, strongest first
    numbers: Signal | None = None                 # strongest number-based candidate
    signals: list = field(default_factory=list)   # every candidate


class Analyzer:
    """Holds the spin history and derives every statistic from it."""

    def __init__(self) -> None:
        self.results: list[int] = []
        self.breaks: set[int] = set()   # indices that start a new unbroken run

    # ---- history -----------------------------------------------------
    def add(self, n: int) -> None:
        if not 0 <= n < N_POCKETS:
            raise ValueError(f"not a roulette number: {n}")
        self.results.append(n)

    def undo(self) -> int | None:
        if not self.results:
            return None
        end = len(self.results)
        if end in self.breaks:          # a pending break moves down with the history
            self.breaks.discard(end)
            self.breaks.add(end - 1)
        return self.results.pop()

    def mark_break(self) -> None:
        """The next result does not directly follow the previous one."""
        if self.results:
            self.breaks.add(len(self.results))

    def clear(self) -> None:
        self.results.clear()
        self.breaks.clear()

    # ---- histograms --------------------------------------------------
    def number_counts(self) -> list[int]:
        counts = [0] * N_POCKETS
        for n in self.results:
            counts[n] += 1
        return counts

    def offset_counts(self) -> list[int]:
        counts = [0] * N_POCKETS
        for i in range(1, len(self.results)):
            if i in self.breaks:
                continue
            d = (POS[self.results[i]] - POS[self.results[i - 1]]) % N_POCKETS
            counts[d] += 1
        return counts

    # ---- inference ---------------------------------------------------
    def signals(self) -> list[Signal]:
        num_counts = self.number_counts()
        off_counts = self.offset_counts()
        n_spins = len(self.results)
        n_trans = sum(off_counts)
        last = self.results[-1] if self.results else None
        out = []
        for h in HYPOTHESES:
            if h.sequential:
                wins = sum(off_counts[d] for d in h.members)
                trials = n_trans
            else:
                wins = sum(num_counts[n] for n in h.members)
                trials = n_spins
            log_e = log_evalue(wins, trials, h.breakeven)
            p_hat = wins / trials if trials else 0.0
            payout = 36.0 / h.k
            if h.sequential:
                numbers = ([] if last is None else
                           sorted(WHEEL[(POS[last] + d) % N_POCKETS] for d in h.members))
            elif h.family == "outside":
                numbers = []
            else:
                numbers = sorted(h.members)
            out.append(Signal(
                hyp=h, wins=wins, trials=trials, log_e=log_e,
                adj_e=math.exp(min(log_e, 700.0)) / N_HYPOTHESES,
                p_hat=p_hat,
                ev_hat=p_hat * payout - 1.0 if trials else FAIR_EV,
                ev_low=wilson_lower(wins, trials) * payout - 1.0 if trials else FAIR_EV,
                numbers_now=numbers,
            ))
        return out

    def next_scores(self, use_sequence: bool = True) -> list[float]:
        """Rough estimate of each number's chance on the next spin (sums to 1).

        It blends how often each number has come up with how far, in wheel
        pockets, results tend to land from the one before. Both parts are
        shrunk hard towards "all equal", so with little data the estimate is
        nearly flat. It is a ranking aid for the bar's picks, not evidence:
        whether any bet is actually profitable is decided by signals().
        """
        n = len(self.results)
        counts = self.number_counts()
        scores = [(c + PRIOR_NUMBER) / (n + N_POCKETS * PRIOR_NUMBER) for c in counts]
        if use_sequence and n >= 2:
            off = self.offset_counts()
            t = sum(off)
            raw = [(c + PRIOR_OFFSET) / (t + N_POCKETS * PRIOR_OFFSET) for c in off]
            # A wheel's physics is smooth: neighbouring distances share evidence.
            kernel = (1, 2, 3, 2, 1)
            smooth = [sum(k * raw[(d + j - 2) % N_POCKETS] for j, k in enumerate(kernel)) / sum(kernel)
                      for d in range(N_POCKETS)]
            last = POS[self.results[-1]]
            scores = [s * smooth[(POS[x] - last) % N_POCKETS] for x, s in enumerate(scores)]
        total = sum(scores)
        return [s / total for s in scores]

    def verdict(self) -> Verdict:
        if not self.results:
            return Verdict(NO_EVIDENCE, 0, None, 0.0)
        sigs = self.signals()
        best = max(sigs, key=lambda s: s.log_e)
        outside = sorted((s for s in sigs if s.hyp.family == "outside"), key=lambda s: -s.log_e)
        numbers = max((s for s in sigs if s.hyp.family != "outside"), key=lambda s: s.log_e)
        need = 1.0 / ALPHA
        meter = 0.0 if best.adj_e <= 1.0 else min(1.0, math.log(best.adj_e) / math.log(need))
        return Verdict(best.level, len(self.results), best, meter, outside, numbers, sigs)

    # ---- descriptive (no predictive value on a fair wheel) -----------
    def describe(self) -> dict:
        counts = self.number_counts()
        n = len(self.results)

        def share(nums) -> float:
            return sum(counts[x] for x in nums) / n if n else 0.0

        order = sorted(range(N_POCKETS), key=lambda x: (-counts[x], x))
        return {
            "spins": n,
            "counts": counts,
            "red": share(RED), "black": share(BLACK), "zero": share({0}),
            "odd": share(range(1, 37, 2)), "even": share(range(2, 37, 2)),
            "low": share(range(1, 19)), "high": share(range(19, 37)),
            "dozen1": share(range(1, 13)), "dozen2": share(range(13, 25)), "dozen3": share(range(25, 37)),
            "col1": share(range(1, 37, 3)), "col2": share(range(2, 37, 3)), "col3": share(range(3, 37, 3)),
            "hot": [(x, counts[x]) for x in order[:5]],
            "cold": [(x, counts[x]) for x in sorted(range(N_POCKETS), key=lambda x: (counts[x], x))[:5]],
        }
