"""The way numbers are rated for the next spin, against the way they were rated before.

    python tests/compare_ratings.py [sessions] [spins]      (a few minutes)

Both ratings are run through the bar's own pick grid (colour, Even | Odd,
1-18 | 19-36, dozen, three numbers) on the same simulated results: a fair
wheel and several kinds of flawed one. Printed for each: how often the
outside picks and the three numbers won, and how often the current rating
found nothing leaning at all (the bar then calls its picks random).

The evidence levels are left out on purpose (every spin is judged as "no
evidence"), so what is compared is the rating alone.
"""
import os
import random
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import app as A  # noqa: E402
import engine as E  # noqa: E402

RUNS = int(sys.argv[1]) if len(sys.argv) > 1 else 20
SPINS = int(sys.argv[2]) if len(sys.argv) > 2 else 400
N = E.N_POCKETS


def old_scores(self, use_sequence=True):
    """Before: frequency and distance, each smoothed by a small fixed prior and nothing else.
    It leaned on whichever numbers happened to have come up most."""
    n = len(self.results)
    scores = [(c + 4.0) / (n + N * 4.0) for c in self.number_counts()]
    if use_sequence and n >= 2:
        off = self.offset_counts()
        t = sum(off)
        raw = [(c + 1.0) / (t + N) for c in off]
        kernel = (1, 2, 3, 2, 1)
        smooth = [sum(k * raw[(d + j - 2) % N] for j, k in enumerate(kernel)) / sum(kernel) for d in range(N)]
        last = E.POS[self.results[-1]]
        scores = [s * smooth[(E.POS[x] - last) % N] for x, s in enumerate(scores)]
    total = sum(scores)
    return [s / total for s in scores]


new_scores = E.Analyzer.next_scores
app = A.App(selftest=tempfile.mkdtemp())           # all but invisible; reads and writes nothing of yours
app.lang = A.Lang("en")
app.bankroll, app.bank_auto, app.session = 0, None, [0, 0]
app.observed = {"straight": [], "dozen": [], "even": []}
app._update_payouts()
OUTSIDE = [h for h in E.HYPOTHESES if h.family == "outside"]


def no_evidence(n):
    sigs = [E.Signal(hyp=h, wins=0, trials=0, log_e=0.0, adj_e=0.0, p_hat=0.0, ev_hat=E.FAIR_EV, ev_low=E.FAIR_EV,
                     k=h.k, fair_p=h.k / N) for h in OUTSIDE]
    return E.Verdict(E.NO_EVIDENCE, n, None, 0.0, sigs, None, sigs)


def run(results):
    """-> [outside picks, won, number picks, won, spins with nothing leaning]"""
    app.analyzer.clear()
    app.meta.clear()
    t = [0, 0, 0, 0, 0]
    for n in results:
        if app.analyzer.results:
            s = app.suggest(no_evidence(len(app.analyzer.results)))
            for members, _ret in s["offer"]["out"]:
                t[0] += 1
                t[1] += n in members
            t[2] += 1
            t[3] += n in s["offer"]["num"][0]
            t[4] += s["conf"][0] == "conf.none"
        app.analyzer.add(n)
    return t


# ---- the wheels ---------------------------------------------------------
def fair(rnd, n):
    return [rnd.randrange(N) for _ in range(n)]


def bag(rnd, n):
    out = []
    while len(out) < n:
        order = list(range(N))
        rnd.shuffle(order)
        out += order
    return out[:n]


def anti_repeat(rnd, n, window=12, p=0.5):
    out = []
    for _ in range(n):
        x = rnd.randrange(N)
        if x in out[-window:] and rnd.random() < p:
            x = rnd.randrange(N)
        out.append(x)
    return out


def sticky(rnd, n, p=0.12):
    out = []
    for _ in range(n):
        out.append(rnd.choice(out[-6:]) if out and rnd.random() < p else rnd.randrange(N))
    return out


def one_number(rnd, n, p=1 / 20):
    return [17 if rnd.random() < (p - 1 / N) / (1 - 1 / N) else rnd.randrange(N) for _ in range(n)]


def sector(rnd, n):
    hot = [E.WHEEL[p] for p in range(8, 15)]
    return [rnd.choice(hot) if rnd.random() < 0.102 else rnd.randrange(N) for _ in range(n)]


def distance(rnd, n, spread=6.0):
    out, pos = [], 0
    for _ in range(n):
        pos = (pos + 12 + round(rnd.gauss(0, spread))) % N
        out.append(E.WHEEL[pos])
    return out


def wide_distance(rnd, n):
    return distance(rnd, n, spread=10.0)


WHEELS = (("fair", fair),
          ("avoids the last 12 results half the time", anti_repeat),
          ("shuffled bag (every number once per 37 spins)", bag),
          ("repeats one of the last 6 results 12% of the time", sticky),
          ("number 17 at 1/20 instead of 1/37", one_number),
          ("seven neighbouring pockets, each 1.6x as likely", sector),
          ("lands ~12 pockets after the last result (spread 6)", distance),
          ("same, spread 10", wide_distance))

t0 = time.time()
print(f"{RUNS} sessions of {SPINS} spins per wheel; chance: outside picks 44.6%, the three numbers 8.1%")
print(f"{'wheel':52s} {'before':>15s} {'now':>15s}   nothing leaning (now)")
for name, gen in WHEELS:
    tot = [[0] * 5, [0] * 5]
    for r in range(RUNS):
        seq = gen(random.Random(1000 + r), SPINS)
        for k, fn in enumerate((old_scores, new_scores)):
            E.Analyzer.next_scores = fn
            tot[k] = [a + b for a, b in zip(tot[k], run(seq))]
    E.Analyzer.next_scores = new_scores
    cells = [f"{100 * t[1] / t[0]:5.1f}% {100 * t[3] / t[2]:5.1f}%" for t in tot]
    print(f"{name:52s} {cells[0]:>15s} {cells[1]:>15s}   {100 * tot[1][4] / tot[1][2]:5.1f}% of spins")
print(f"(outside picks, then the three numbers; {time.time() - t0:.0f} s)")
app.root.destroy()
