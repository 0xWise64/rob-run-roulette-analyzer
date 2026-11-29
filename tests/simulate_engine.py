"""Checks the engine's statistical claims by simulation.

    python tests/simulate_engine.py          (about two minutes)

1. a fast numpy re-implementation agrees with engine.log_evalue / Analyzer
2. fair wheel: how often is anything EVER reported as confirmed (must be <= ALPHA)
3. biased wheels: how many spins until a bias is confirmed
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as E  # noqa: E402

rng = np.random.default_rng(12345)
H = E.HYPOTHESES
M = len(H)
POS = np.array([E.POS[n] for n in range(37)])
SHIFTS = np.array(E._LOGIT_SHIFTS)

# membership matrices
A_num = np.zeros((37, M), dtype=np.float64)   # number -> hypothesis (marginal)
A_off = np.zeros((37, M), dtype=np.float64)   # offset -> hypothesis (sequential)
seq = np.zeros(M, dtype=bool)
be = np.array([h.breakeven for h in H])
for j, h in enumerate(H):
    seq[j] = h.sequential
    for m in h.members:
        (A_off if h.sequential else A_num)[m, j] = 1.0

base = np.log(be / (1 - be))
P = 1 / (1 + np.exp(-(base[:, None] + SHIFTS[None, :])))          # (M, J)
LA = np.log(P / be[:, None])                                       # win term
LB = np.log((1 - P) / (1 - be[:, None]))                           # loss term


def log_e_paths(results):
    """(N, M) matrix of log e-values after each spin."""
    n = len(results)
    wins_num = np.cumsum(A_num[results], axis=0)                   # (N, M)
    offs = (POS[results[1:]] - POS[results[:-1]]) % 37
    wins_off = np.vstack([np.zeros((1, M)), np.cumsum(A_off[offs], axis=0)])
    wins = np.where(seq[None, :], wins_off, wins_num)
    trials = np.where(seq[None, :], np.arange(0, n)[:, None], np.arange(1, n + 1)[:, None]).astype(float)
    terms = wins[:, :, None] * LA[None] + (trials - wins)[:, :, None] * LB[None]
    top = terms.max(axis=2)
    return top + np.log(np.exp(terms - top[:, :, None]).sum(axis=2)) - math.log(len(SHIFTS))


# ---- 1. agreement with the engine --------------------------------------
res = rng.integers(0, 37, size=400)
paths = log_e_paths(res)
an = E.Analyzer()
for x in res:
    an.add(int(x))
sig = an.signals()
worst = max(abs(s.log_e - paths[-1, j]) for j, s in enumerate(sig))
print(f"[1] numpy vs engine max |diff| in log e: {worst:.2e}  (hypotheses={M})")
assert worst < 1e-9

# ---- 2. false alarms on a fair wheel -----------------------------------
thr = math.log(M / E.ALPHA)
RUNS, SPINS = 400, 6000
t0 = time.time()
alarms = watch = 0
for r in range(RUNS):
    mx = log_e_paths(rng.integers(0, 37, size=SPINS)).max()
    alarms += mx >= thr
    watch += mx >= thr - math.log(10)
print(f"[2] fair wheel, {RUNS} runs x {SPINS} spins ({time.time() - t0:.0f}s):")
print(f"    ever CONFIRMED: {alarms}/{RUNS} = {alarms / RUNS:.2%}  (guarantee: <= {E.ALPHA:.0%})")
print(f"    ever WATCH    : {watch}/{RUNS} = {watch / RUNS:.2%}  (guarantee: <= {10 * E.ALPHA:.0%})")
assert alarms / RUNS <= 3 * E.ALPHA, "false-alarm rate is far above the guarantee"


# ---- 3. detection speed on biased wheels --------------------------------
def detect_time(gen, spins, runs=60):
    times = []
    for _ in range(runs):
        hit = np.nonzero(log_e_paths(gen(spins)).max(axis=1) >= thr)[0]
        times.append(hit[0] + 1 if len(hit) else None)
    found = [t for t in times if t is not None]
    return len(found), runs, (int(np.median(found)) if found else None)


def marginal(weights):
    p = np.array(weights, dtype=float)
    p /= p.sum()
    return lambda n: rng.choice(37, size=n, p=p)


def physics(mean, sd):
    def gen(n):
        offs = np.rint(rng.normal(mean, sd, size=n)).astype(int)
        return np.array(E.WHEEL)[np.cumsum(offs) % 37]
    return gen


w = np.ones(37)
w[17] = 37 / 20
cases = {
    "number 17 at ~1/20 (fair 1/37)": (marginal(w), 20000),
    "red at 55% of non-zero spins": (marginal([1 if n == 0 else (1.222 if n in E.RED else 1.0) for n in range(37)]), 20000),
    "result ~12 pockets after the last, sd 6": (physics(12, 6), 4000),
    "result ~12 pockets after the last, sd 3": (physics(12, 3), 2000),
    "result ~12 pockets after the last, sd 1": (physics(12, 1), 1000),
}
print("[3] biased wheels (spins until confirmed):")
for name, (gen, spins) in cases.items():
    ok, runs, med = detect_time(gen, spins)
    print(f"    {name:42s} detected {ok}/{runs}, median spins = {med}")
