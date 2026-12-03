"""Roulette statistics engine (European single-zero wheel).

The engine answers one question honestly: "is there a bet with a positive
expected value, given the spins seen so far and what the game pays?"

It looks for several kinds of flaw a video-game wheel can have:

  * marginal bias    - a number, a group of neighbouring wheel pockets or an
                       outside bet that comes up more often than its payout
                       justifies;
  * distance pattern - the result landing a preferred distance (in wheel
                       pockets) from the previous result, or from the one
                       before that - what a sloppy physics simulation, or one
                       that alternates direction, produces;
  * memory           - numbers that avoid repeating ("shuffled bag" generators)
                       or that repeat too readily.

Every candidate is tested with an anytime-valid test (a likelihood-ratio
"e-process" against "this bet is not profitable"). Candidates share a
false-alarm budget through weights, so the guarantee holds no matter how often
the result is looked at: on a wheel with no profitable bet, the chance that
ANY candidate is EVER reported as confirmed is at most ALPHA.

Payouts are a parameter. If the game itself pays more than the standard table,
a bet can be profitable on a perfectly fair wheel; rule_edges() reports that.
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

ALPHA = 0.01          # lifetime false-alarm budget shared by all candidates
SECTOR_HALF = 1       # a "sector" is a pocket with its neighbour on each side: 3 numbers
# Alternatives a yes/no bet is tested against, as shifts of its win probability
# in log-odds: from a +5% relative edge up to a near-deterministic wheel.
_LOGIT_SHIFTS = (0.05, 0.1, 0.2, 0.4, 0.8, 1.6, 3.2)
# Smooth "the result tends to land around here" alternatives (von Mises on the
# wheel): spreads of roughly 6, 4 and 2.5 pockets.
KAPPAS = (1.0, 2.5, 6.0)
RECENCY_WINDOWS = (6, 12, 18, 24, 36)
FAIR_EV = -1.0 / N_POCKETS   # -2.70% on every standard bet
# next_scores(): priors, counted in observations, that hold each ingredient
# back while the history is short, and the classes of "how many spins since
# this number last came up".
PRIOR_NUMBER = 20.0          # per number
PRIOR_OFFSET = 3.0           # per wheel distance
PRIOR_GAP = 100.0            # in all
GAP_EDGES = (6, 12, 24, 48)  # up to 6 spins ago, up to 12, 24, 48, longer
LEAN_Z = 1.2816              # an ingredient counts once its scatter beats what chance gives 9 times in 10

# Share of the false-alarm budget given to each family of candidates (sums to 1).
FAMILY_WEIGHT = {
    "number": 0.10, "sector": 0.08, "outside": 0.07, "arc": 0.10,        # marginal
    "offset": 0.07, "offset_sector": 0.08, "offset_arc": 0.20,           # distance from the last result
    "offset2_arc": 0.15,                                                 # distance from the one before
    "recency": 0.15,                                                     # memory
}
_EVEN_KEYS = ("red", "black", "odd", "even", "low", "high")
_LAG = {"offset": 1, "offset_sector": 1, "offset_arc": 1, "offset2_arc": 2}


def color_of(n: int) -> str:
    if n == 0:
        return "green"
    return "red" if n in RED else "black"


def sector(center_pos: int) -> list[int]:
    """Wheel positions of the sector centred on a wheel position."""
    return [(center_pos + j) % N_POCKETS for j in range(-SECTOR_HALF, SECTOR_HALF + 1)]


@dataclass(frozen=True)
class Payouts:
    """What the game returns per unit staked when a bet wins, stake included."""
    straight: float = 36.0     # a single number (35 to 1)
    dozen: float = 3.0         # dozens and the 2to1 rows (2 to 1)
    even: float = 2.0          # red/black, odd/even, 1-18/19-36 (1 to 1)
    zero_even: float = 0.0     # share of an even-money stake returned when zero hits

    def rule_edges(self) -> dict:
        """Expected value of each kind of bet on a perfectly fair wheel."""
        n = N_POCKETS
        return {"straight": self.straight / n - 1.0,
                "dozen": 12 * self.dozen / n - 1.0,
                "even": (18 * self.even + self.zero_even) / n - 1.0}


STANDARD = Payouts()


@dataclass(frozen=True)
class Hypothesis:
    key: str
    family: str            # see FAMILY_WEIGHT
    label: str             # plain description for logs (display names live in texts.py)
    members: frozenset     # numbers (marginal families) or wheel distances (distance families)
    anchor: int = -1       # the number, wheel position, distance or window it is built around
    kappa: float = 0.0     # concentration, for the smooth families
    weight: float = 0.0    # its share of the false-alarm budget

    @property
    def k(self) -> int:
        return len(self.members)

    @property
    def lag(self) -> int:
        """1 or 2 when the bet depends on the previous result or the one before it."""
        return _LAG.get(self.family, 0)

    @property
    def sequential(self) -> bool:
        return self.lag > 0

    def total_return(self, pay: Payouts = STANDARD, k: int | None = None) -> float:
        """Returned per unit staked when the bet wins (the stake spread evenly over its numbers)."""
        if self.family == "outside":
            return pay.even if self.key in _EVEN_KEYS else pay.dozen
        return pay.straight / (k or self.k)

    def breakeven(self, pay: Payouts = STANDARD) -> float:
        """Win probability at which the bet neither wins nor loses on average."""
        if self.family == "outside" and self.key in _EVEN_KEYS:
            return (1.0 - pay.zero_even / N_POCKETS) / pay.even
        return 1.0 / self.total_return(pay)


def _vonmises(kappa: float) -> list[float]:
    """A smooth bump over the 37 wheel distances, centred on 0."""
    w = [math.exp(kappa * math.cos(2 * math.pi * d / N_POCKETS)) for d in range(N_POCKETS)]
    s = sum(w)
    return [x / s for x in w]


def _project(q: list[float], cap: float) -> list[float] | None:
    """The distribution closest to q in which no outcome is likelier than cap.

    This is the reverse information projection of q on "no single number is
    profitable"; q / projection is then a valid likelihood ratio against every
    wheel in that set. None when no distribution satisfies the cap (the payout
    is so generous that every wheel has a profitable number).
    """
    if cap * len(q) <= 1.0 + 1e-12:
        return None
    lo, hi = 1.0, 1e9
    for _ in range(200):
        c = (lo + hi) / 2
        if sum(min(cap, c * x) for x in q) > 1.0:
            hi = c
        else:
            lo = c
    return [min(cap, lo * x) for x in q]


def _arc_offsets(kappa: float) -> list[int]:
    """Distances from the centre that a smooth alternative says are worth betting."""
    q = _vonmises(kappa)
    p = _project(q, 1.0 / STANDARD.straight)
    return [d if d <= N_POCKETS // 2 else d - N_POCKETS
            for d in range(N_POCKETS) if q[d] > p[d] * (1 + 1e-9)]


def _build_hypotheses() -> list[Hypothesis]:
    raw: list[tuple] = []          # (key, family, label, members, anchor, kappa)
    for n in range(N_POCKETS):
        raw.append((f"n{n}", "number", f"number {n}", frozenset({n}), n, 0.0))
    for n in range(N_POCKETS):
        nums = frozenset(WHEEL[p] for p in sector(POS[n]))
        raw.append((f"s{n}", "sector", f"wheel sector around {n}", nums, n, 0.0))
    # Outside bets, as printed on the table. col1/col2/col3 are the "2 to 1"
    # rows: bottom (1, 4 .. 34), middle (2, 5 .. 35) and top (3, 6 .. 36).
    outside = {
        "red": RED, "black": BLACK,
        "odd": frozenset(range(1, 37, 2)), "even": frozenset(range(2, 37, 2)),
        "low": frozenset(range(1, 19)), "high": frozenset(range(19, 37)),
        "dozen1": frozenset(range(1, 13)), "dozen2": frozenset(range(13, 25)),
        "dozen3": frozenset(range(25, 37)),
        "col1": frozenset(range(1, 37, 3)), "col2": frozenset(range(2, 37, 3)),
        "col3": frozenset(range(3, 37, 3)),
    }
    for key, nums in outside.items():
        raw.append((key, "outside", key, frozenset(nums), -1, 0.0))
    for d in range(N_POCKETS):
        raw.append((f"o{d}", "offset", f"{d} pockets after the previous result", frozenset({d}), d, 0.0))
    for d in range(N_POCKETS):
        raw.append((f"os{d}", "offset_sector", f"about {d} pockets after the previous result",
                    frozenset(sector(d)), d, 0.0))
    for kappa in KAPPAS:
        arc = _arc_offsets(kappa)
        tag = str(kappa).replace(".", "_")
        for c in range(N_POCKETS):
            nums = frozenset(WHEEL[(c + j) % N_POCKETS] for j in arc)
            dists = frozenset((c + j) % N_POCKETS for j in arc)
            raw.append((f"a{c}k{tag}", "arc", f"wheel arc of {len(arc)} around {WHEEL[c]}", nums, c, kappa))
            raw.append((f"oa{c}k{tag}", "offset_arc", f"within {len(arc) // 2} of {c} pockets after the previous result",
                        dists, c, kappa))
            raw.append((f"o2a{c}k{tag}", "offset2_arc",
                        f"within {len(arc) // 2} of {c} pockets after the result before last", dists, c, kappa))
    for window in RECENCY_WINDOWS:
        raw.append((f"fresh{window}", "recency", f"a number not seen in the last {window} spins",
                    frozenset(), window, 0.0))
        raw.append((f"seen{window}", "recency", f"a number seen in the last {window} spins",
                    frozenset(), window, 0.0))
    sizes: dict = {}
    for r in raw:
        sizes[r[1]] = sizes.get(r[1], 0) + 1
    return [Hypothesis(key, fam, label, members, anchor, kappa, FAMILY_WEIGHT[fam] / sizes[fam])
            for key, fam, label, members, anchor, kappa in raw]


HYPOTHESES = _build_hypotheses()
N_HYPOTHESES = len(HYPOTHESES)


def _logit(p: float) -> float:
    return math.log(p / (1.0 - p))


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def _step_logs(breakeven: float) -> list[tuple[float, float]]:
    """For each alternative: log likelihood ratio of a win and of a loss."""
    base = _logit(breakeven)
    out = []
    for shift in _LOGIT_SHIFTS:
        p = _sigmoid(base + shift)
        out.append((math.log(p / breakeven), math.log((1.0 - p) / (1.0 - breakeven))))
    return out


def _mix(terms: list[float]) -> float:
    """log of the average of exp(terms)."""
    top = max(terms)
    return top + math.log(sum(math.exp(t - top) for t in terms)) - math.log(len(terms))


def log_evalue(wins: int, trials: int, breakeven: float) -> float:
    """log of the mixture likelihood ratio against "win probability <= breakeven".

    For any true win probability at or below break-even this process is a
    non-negative supermartingale starting at 1, so by Ville's inequality it
    exceeds 1/a at any time with probability at most a.
    """
    if trials <= 0 or not 0.0 < breakeven < 1.0:
        return 0.0
    return _mix([wins * a + (trials - wins) * b for a, b in _step_logs(breakeven)])


def chi2_point(df: int, z: float) -> float:
    """The value a chi-square with df degrees of freedom exceeds as often as a
    standard normal exceeds z (Wilson-Hilferty; within 1% from df = 3 up)."""
    a = 2.0 / (9.0 * df)
    return df * (1.0 - a + z * math.sqrt(a)) ** 3


def lean(observed, expected, prior: float) -> float:
    """How far a set of counts may be trusted over what a fair wheel expects: 0 not at all, 1 fully.

    Three limits apply:

      * with fewer observations than cells the counts say nothing;
      * the counts must scatter more than chance usually scatters them. The
        weight is 1 - c / chi-square, where c is the value a fair wheel stays
        under 9 times in 10 (LEAN_Z): zero for anything chance alone easily
        produces, near one for counts far from fair;
      * a prior worth `prior` observations, so a short history cannot lean far.
    """
    cells = [(o, e) for o, e in zip(observed, expected) if e > 0]
    total = sum(e for _o, e in cells)
    if len(cells) < 2 or total < len(cells):
        return 0.0
    chi2 = sum((o - e) ** 2 / e for o, e in cells)
    if chi2 <= 0:
        return 0.0
    return max(0.0, min(total / (total + prior), 1.0 - chi2_point(len(cells) - 1, LEAN_Z) / chi2))


def wilson_lower(wins: int, trials: int, z: float = 1.96) -> float:
    if trials <= 0:
        return 0.0
    p = wins / trials
    denom = 1.0 + z * z / trials
    centre = p + z * z / (2 * trials)
    spread = z * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials))
    return max(0.0, (centre - spread) / denom)


class _Tables:
    """Likelihood-ratio tables that depend on what the game pays."""

    def __init__(self, pay: Payouts) -> None:
        cap = 1.0 / pay.straight
        self.arc_lr: dict = {}                     # kappa -> log ratio by distance from the centre
        for kappa in KAPPAS:
            q = _vonmises(kappa)
            p = _project(q, cap)
            self.arc_lr[kappa] = None if p is None else [math.log(a / b) for a, b in zip(q, p)]
        self.recency: list = [None] * (N_POCKETS + 1)       # bet size -> step logs
        for k in range(1, N_POCKETS):
            if k / pay.straight < 1.0:
                self.recency[k] = _step_logs(k / pay.straight)


_TABLES: dict = {}


def _tables(pay: Payouts) -> _Tables:
    if pay not in _TABLES:
        _TABLES[pay] = _Tables(pay)
    return _TABLES[pay]


# Evidence levels
NO_EVIDENCE, WEAK, WATCH, CONFIRMED = 0, 1, 2, 3


def level_of(adj_e: float) -> int:
    """Evidence level of one candidate from its budget-adjusted e-value."""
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
    adj_e: float              # e-value times the candidate's share of the budget
    p_hat: float
    ev_hat: float             # expected value per unit staked at the observed rate
    ev_low: float             # same, at a conservative lower bound of the rate
    k: int                    # how many numbers the bet covers on the next spin
    fair_p: float             # win probability of the bet on a fair wheel
    numbers_now: list = field(default_factory=list)   # what to cover on the next spin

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
        self._rec = None                # running state of the memory tests
        self._gap = None                # running state of the "spins since last seen" tally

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
        self._rec = self._gap = None
        return self.results.pop()

    def mark_break(self) -> None:
        """The next result does not directly follow the previous one."""
        if self.results:
            self.breaks.add(len(self.results))

    def clear(self) -> None:
        self.results.clear()
        self.breaks.clear()
        self._rec = self._gap = None

    # ---- histograms --------------------------------------------------
    def number_counts(self) -> list[int]:
        counts = [0] * N_POCKETS
        for n in self.results:
            counts[n] += 1
        return counts

    def offset_counts(self, lag: int = 1) -> list[int]:
        """How often each wheel distance separated a result from the one `lag` spins earlier."""
        counts = [0] * N_POCKETS
        res = self.results
        for i in range(lag, len(res)):
            if any(i - j in self.breaks for j in range(lag)):
                continue
            counts[(POS[res[i]] - POS[res[i - lag]]) % N_POCKETS] += 1
        return counts

    def chain_ok(self, lag: int) -> bool:
        """True when the next result will directly follow the last `lag` recorded ones."""
        n = len(self.results)
        return n >= lag and not any(n - j in self.breaks for j in range(lag))

    def numbers_for(self, h: Hypothesis, next_follows: bool | None = None) -> list[int]:
        """The numbers candidate h says to cover on the next spin ([] if it cannot say).

        next_follows overrides the question "will the next result directly
        follow the last recorded one" (the caller may know from round timing).
        """
        res = self.results
        n = len(res)
        if h.family == "outside":
            return []
        if h.family == "recency":
            if n < h.anchor:
                return []
            seen = set(res[-h.anchor:])
            return sorted(seen) if h.key.startswith("seen") else sorted(set(range(N_POCKETS)) - seen)
        lag = h.lag
        if not lag:
            return sorted(h.members)
        if n < lag:
            return []
        follows = (n not in self.breaks) if next_follows is None else next_follows
        earlier_ok = not any(n - j in self.breaks for j in range(1, lag))
        if not (follows and earlier_ok):
            return []
        ref = POS[res[-lag]]
        return sorted(WHEEL[(ref + d) % N_POCKETS] for d in h.members)

    # ---- memory tests (need the order of results, so they run incrementally) ----
    def _recency(self, pay: Payouts) -> dict:
        res = self.results
        st = self._rec
        if st is None or st["pay"] != pay or st["done"] > len(res) or st["tail"] != res[:st["done"]][-3:]:
            st = self._rec = {"pay": pay, "done": 0, "tail": [], "last": [-10 ** 9] * N_POCKETS,
                              "acc": {h.key: [0.0] * len(_LOGIT_SHIFTS) + [0, 0, 0.0, 0]     # logs.., wins, trials, returned, sum k
                                      for h in HYPOTHESES if h.family == "recency"}}
        table = _tables(pay).recency
        last = st["last"]
        nshift = len(_LOGIT_SHIFTS)
        for t in range(st["done"], len(res)):
            x = res[t]
            for window in RECENCY_WINDOWS:
                if t < window:
                    continue
                k_seen = sum(1 for v in last if v >= t - window)
                hit_seen = last[x] >= t - window
                for key, k, hit in ((f"seen{window}", k_seen, hit_seen),
                                    (f"fresh{window}", N_POCKETS - k_seen, not hit_seen)):
                    steps = table[k] if 0 < k < N_POCKETS else None
                    if steps is None:
                        continue
                    acc = st["acc"][key]
                    for j, (a, b) in enumerate(steps):
                        acc[j] += a if hit else b
                    acc[nshift] += hit
                    acc[nshift + 1] += 1
                    acc[nshift + 2] += pay.straight / k if hit else 0.0
                    acc[nshift + 3] += k
            last[x] = t
        st["done"] = len(res)
        st["tail"] = res[-3:]
        return st

    # ---- inference ---------------------------------------------------
    def signals(self, pay: Payouts = STANDARD) -> list[Signal]:
        res = self.results
        n = len(res)
        num_counts = self.number_counts()
        pos_counts = [num_counts[WHEEL[p]] for p in range(N_POCKETS)]
        off = {1: self.offset_counts(1), 2: self.offset_counts(2)}
        totals = {1: sum(off[1]), 2: sum(off[2])}
        tables = _tables(pay)
        rec = self._recency(pay)
        nshift = len(_LOGIT_SHIFTS)
        out = []
        for h in HYPOTHESES:
            fam, lag = h.family, h.lag
            k, fair_p = h.k, h.k / N_POCKETS
            numbers = self.numbers_for(h)
            returned = None
            if fam == "recency":
                acc = rec["acc"][h.key]
                wins, trials = acc[nshift], acc[nshift + 1]
                log_e = _mix(acc[:nshift]) if trials else 0.0
                k = len(numbers)
                fair_p = (acc[nshift + 3] / trials / N_POCKETS) if trials else 0.0
                returned = acc[nshift + 2]
            else:
                if lag:
                    counts, trials = off[lag], totals[lag]
                    wins = sum(counts[d] for d in h.members)
                else:
                    counts, trials = pos_counts, n
                    wins = sum(num_counts[x] for x in h.members)
                if h.kappa:
                    lr = tables.arc_lr[h.kappa]
                    log_e = 0.0 if lr is None else sum(c * lr[(d - h.anchor) % N_POCKETS]
                                                       for d, c in enumerate(counts) if c)
                else:
                    log_e = log_evalue(wins, trials, h.breakeven(pay))
            p_hat = wins / trials if trials else 0.0
            ret = h.total_return(pay, k) if k else 0.0
            if not trials:
                ev_hat = ev_low = FAIR_EV
            elif returned is not None:               # the bet changed size from spin to spin
                ev_hat = returned / trials - 1.0
                ev_low = wilson_lower(wins, trials) / p_hat * (ev_hat + 1.0) - 1.0 if wins else -1.0
            else:
                ev_hat = p_hat * ret - 1.0
                ev_low = wilson_lower(wins, trials) * ret - 1.0
            out.append(Signal(hyp=h, wins=wins, trials=trials, log_e=log_e,
                              adj_e=math.exp(min(log_e, 700.0)) * h.weight,
                              p_hat=p_hat, ev_hat=ev_hat, ev_low=ev_low, k=k, fair_p=fair_p,
                              numbers_now=numbers))
        return out

    @staticmethod
    def _gap_class(gap: int) -> int:
        for i, edge in enumerate(GAP_EDGES):
            if gap <= edge:
                return i
        return len(GAP_EDGES)

    def _gaps(self) -> dict:
        """Running tally of results by how long ago their number had last come up.

        Before each spin every number belongs to a class (see GAP_EDGES) by
        the spins since it was last seen; a number not seen yet counts from
        the start of the record. hits[c] is how often the result came from
        class c, exp[c] what a fair wheel expects (the class's share of the
        37 pockets, summed over the spins).
        """
        res = self.results
        st = self._gap
        if st is None or st["done"] > len(res) or st["tail"] != res[:st["done"]][-3:]:
            classes = len(GAP_EDGES) + 1
            st = self._gap = {"done": 0, "tail": [], "last": [-1] * N_POCKETS,
                              "hits": [0] * classes, "exp": [0.0] * classes}
        last = st["last"]
        for t in range(st["done"], len(res)):
            sizes = [0] * len(st["hits"])
            for seen in last:
                sizes[self._gap_class(t - seen)] += 1
            for c, size in enumerate(sizes):
                st["exp"][c] += size / N_POCKETS
            st["hits"][self._gap_class(t - last[res[t]])] += 1
            last[res[t]] = t
        st["done"] = len(res)
        st["tail"] = res[-3:]
        return st

    def score_parts(self, use_sequence: bool = True) -> dict:
        """The three ingredients of next_scores(): for each, how far it is trusted (0..1)
        and the factor it gives every number."""
        res = self.results
        n = len(res)
        flat = [1.0] * N_POCKETS
        parts = {"frequency": (0.0, flat), "distance": (0.0, flat), "gap": (0.0, flat)}
        if not n:
            return parts
        # 1. how often each number has come up
        counts = self.number_counts()
        fair = n / N_POCKETS
        w = lean(counts, [fair] * N_POCKETS, PRIOR_NUMBER * N_POCKETS)
        parts["frequency"] = (w, [1.0 + w * (c / fair - 1.0) for c in counts])
        # 2. how far, in wheel pockets, results land from the one before
        if use_sequence and n >= 2:
            off = self.offset_counts()
            t = sum(off)
            if t:
                fair = t / N_POCKETS
                w = lean(off, [fair] * N_POCKETS, PRIOR_OFFSET * N_POCKETS)
                raw = [1.0 + w * (c / fair - 1.0) for c in off]
                # A wheel's physics is smooth: neighbouring distances share evidence.
                kernel = (1, 2, 3, 2, 1)
                smooth = [sum(k * raw[(d + j - 2) % N_POCKETS] for j, k in enumerate(kernel)) / sum(kernel)
                          for d in range(N_POCKETS)]
                last = POS[res[-1]]
                parts["distance"] = (w, [smooth[(POS[x] - last) % N_POCKETS] for x in range(N_POCKETS)])
        # 3. how long since each number last came up (a generator that avoids, or favours, repeats)
        st = self._gaps()
        w = lean(st["hits"], st["exp"], PRIOR_GAP)
        by_class = [1.0 + w * (h / e - 1.0) if e > 0 else 1.0 for h, e in zip(st["hits"], st["exp"])]
        parts["gap"] = (w, [by_class[self._gap_class(n - seen)] for seen in st["last"]])
        return parts

    def next_scores(self, use_sequence: bool = True) -> list[float]:
        """Rough estimate of each number's chance on the next spin (sums to 1).

        Three ingredients are multiplied: how often each number has come up,
        how far results tend to land from the one before, and how long since
        each number last came up. Each one counts only once its counts scatter
        more than a fair wheel usually scatters them (see lean()), so on a
        fair wheel the estimate is flat nearly all the time instead of
        chasing whichever numbers happened to come up most.

        It is a ranking aid for the bar's picks, not evidence: whether any bet
        is actually profitable is decided by signals().
        """
        scores = [1.0] * N_POCKETS
        for _weight, factors in self.score_parts(use_sequence).values():
            scores = [s * max(f, 1e-6) for s, f in zip(scores, factors)]
        # Exact ties are broken differently from spin to spin: when nothing
        # leans anywhere, no number deserves to be shown every time.
        n = len(self.results)
        scores = [s * (1.0 + 1e-9 * ((x * 7919 + n * 104729) % 1009)) for x, s in enumerate(scores)]
        total = sum(scores)
        return [s / total for s in scores]

    def verdict(self, pay: Payouts = STANDARD) -> Verdict:
        if not self.results:
            return Verdict(NO_EVIDENCE, 0, None, 0.0)
        sigs = self.signals(pay)
        best = max(sigs, key=lambda s: s.adj_e)
        outside = sorted((s for s in sigs if s.hyp.family == "outside"), key=lambda s: -s.log_e)
        numbers = max((s for s in sigs if s.hyp.family != "outside"), key=lambda s: s.adj_e)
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
