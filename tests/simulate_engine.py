"""Checks the engine's statistical claims by simulation.

    python tests/simulate_engine.py          (a few minutes)

1. a fast numpy re-implementation agrees with engine.Analyzer on every candidate
2. fair wheel: how often is anything EVER reported as confirmed (must be <= ALPHA)
3. flawed wheels: how many spins until the flaw is confirmed
"""
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import engine as E  # noqa: E402

rng = np.random.default_rng(12345)
N = E.N_POCKETS
H = E.HYPOTHESES
PAY = E.STANDARD
POS = np.array([E.POS[n] for n in range(N)])
WHEEL = np.array(E.WHEEL)
SHIFTS = np.array(E._LOGIT_SHIFTS)
LOGW = np.array([math.log(h.weight) for h in H])
IDX = {fam: [j for j, h in enumerate(H) if h.family == fam] for fam in E.FAMILY_WEIGHT}


def step_logs(be):
    """(win log-ratios, loss log-ratios) for break-even probabilities be (array)."""
    base = np.log(be / (1 - be))
    p = 1 / (1 + np.exp(-(base[..., None] + SHIFTS)))
    return np.log(p / be[..., None]), np.log((1 - p) / (1 - be[..., None]))


def mix(terms):
    top = terms.max(axis=-1)
    return top + np.log(np.exp(terms - top[..., None]).sum(axis=-1)) - math.log(terms.shape[-1])


# ---- yes/no candidates: number, sector, outside (by number); offset, offset_sector (by distance)
BIN = {}
for fam in ("number", "sector", "outside", "offset", "offset_sector"):
    member = np.zeros((N, len(IDX[fam])))
    for c, j in enumerate(IDX[fam]):
        member[list(H[j].members), c] = 1.0
    la, lb = step_logs(np.array([H[j].breakeven(PAY) for j in IDX[fam]]))
    BIN[fam] = (member, la, lb)

# ---- smooth candidates: log ratio of every outcome for every (centre, kappa)
ARC = {}
tables = E._tables(PAY)
for fam in ("arc", "offset_arc", "offset2_arc"):
    lr = np.zeros((N, len(IDX[fam])))
    for c, j in enumerate(IDX[fam]):
        h = H[j]
        base = np.array(tables.arc_lr[h.kappa])
        lr[:, c] = base[(np.arange(N) - h.anchor) % N]
    ARC[fam] = lr

# ---- memory candidates
REC_STEPS = [None] * (N + 1)
for k in range(1, N):
    if tables.recency[k] is not None:
        REC_STEPS[k] = (np.array([a for a, _ in tables.recency[k]]), np.array([b for _, b in tables.recency[k]]))


def onehot(x):
    m = np.zeros((len(x), N))
    m[np.arange(len(x)), x] = 1.0
    return m


def log_e_paths(res):
    """(spins, candidates) matrix: log e-value of every candidate after each spin."""
    n = len(res)
    out = np.zeros((n, len(H)))
    num = np.cumsum(onehot(res), axis=0)                           # counts by number
    pos = np.cumsum(onehot(POS[res]), axis=0)                      # counts by wheel position
    off1 = np.vstack([np.zeros((1, N)), np.cumsum(onehot((POS[res[1:]] - POS[res[:-1]]) % N), axis=0)])
    off2 = np.vstack([np.zeros((2, N)), np.cumsum(onehot((POS[res[2:]] - POS[res[:-2]]) % N), axis=0)])
    spins = np.arange(1, n + 1)[:, None].astype(float)
    for fam, counts, trials in (("number", num, spins), ("sector", num, spins), ("outside", num, spins),
                                ("offset", off1, spins - 1), ("offset_sector", off1, spins - 1)):
        member, la, lb = BIN[fam]
        wins = counts @ member
        out[:, IDX[fam]] = mix(wins[:, :, None] * la[None] + (trials - wins)[:, :, None] * lb[None])
    for fam, counts in (("arc", pos), ("offset_arc", off1), ("offset2_arc", off2)):
        out[:, IDX[fam]] = counts @ ARC[fam]
    # memory: when was each number last seen before spin t
    idx = np.where(onehot(res) > 0, np.arange(n)[:, None], -10 ** 9)
    last = np.vstack([np.full((1, N), -10 ** 9), np.maximum.accumulate(idx, axis=0)[:-1]])   # before spin t
    t = np.arange(n)
    own = last[t, res]
    for j in IDX["recency"]:
        h = H[j]
        w = h.anchor
        k_seen = (last >= (t - w)[:, None]).sum(axis=1)
        hit_seen = own >= t - w
        k, hit = (k_seen, hit_seen) if h.key.startswith("seen") else (N - k_seen, ~hit_seen)
        steps = np.zeros((n, len(SHIFTS)))
        for kk in np.unique(k):
            if REC_STEPS[kk] is None:
                continue
            rows = (k == kk) & (t >= w)
            steps[rows & hit] = REC_STEPS[kk][0]
            steps[rows & ~hit] = REC_STEPS[kk][1]
        out[:, j] = mix(np.cumsum(steps, axis=0))
    return out


# ---- 1. agreement with the engine --------------------------------------
res = rng.integers(0, N, size=500)
paths = log_e_paths(res)
an = E.Analyzer()
for x in res:
    an.add(int(x))
sig = an.signals(PAY)
diff = np.array([abs(s.log_e - paths[-1, j]) for j, s in enumerate(sig)])
print(f"[1] numpy vs engine, {len(H)} candidates: max |diff| in log e = {diff.max():.2e}")
assert diff.max() < 1e-6, [(H[j].key, diff[j]) for j in np.argsort(-diff)[:3]]
assert abs(sum(h.weight for h in H) - 1.0) < 1e-9

# ---- 2. false alarms on a fair wheel -----------------------------------
thr = math.log(1 / E.ALPHA)
RUNS, SPINS = 300, 6000
t0 = time.time()
alarms = watch = 0
by_family = {}
for r in range(RUNS):
    adj = log_e_paths(rng.integers(0, N, size=SPINS)) + LOGW
    mx = adj.max()
    alarms += mx >= thr
    watch += mx >= thr - math.log(10)
    if mx >= thr - math.log(10):
        fam = H[int(np.unravel_index(adj.argmax(), adj.shape)[1])].family
        by_family[fam] = by_family.get(fam, 0) + 1
print(f"[2] fair wheel, {RUNS} runs x {SPINS} spins ({time.time() - t0:.0f}s):")
print(f"    ever CONFIRMED: {alarms}/{RUNS} = {alarms / RUNS:.2%}  (guarantee: <= {E.ALPHA:.0%})")
print(f"    ever WATCH    : {watch}/{RUNS} = {watch / RUNS:.2%}  (guarantee: <= {10 * E.ALPHA:.0%})  {by_family}")
assert alarms / RUNS <= 3 * E.ALPHA, "false-alarm rate is far above the guarantee"


# ---- 3. detection speed on flawed wheels --------------------------------
def detect(gen, spins, runs=40):
    times, fams = [], {}
    for _ in range(runs):
        adj = log_e_paths(gen(spins)) + LOGW
        hit = np.nonzero(adj.max(axis=1) >= thr)[0]
        if len(hit):
            times.append(hit[0] + 1)
            fam = H[int(adj[hit[0]].argmax())].family
            fams[fam] = fams.get(fam, 0) + 1
    return len(times), runs, (int(np.median(times)) if times else None), max(fams, key=fams.get) if fams else "-"


def marginal(weights):
    p = np.array(weights, dtype=float)
    p /= p.sum()
    return lambda n: rng.choice(N, size=n, p=p)


def physics(mean, sd, alternate=False):
    def gen(n):
        offs = np.rint(rng.normal(mean, sd, size=n)).astype(int)
        if alternate:
            offs[1::2] *= -1
        return WHEEL[np.cumsum(offs) % N]
    return gen


def bag(n):
    """A 'shuffled bag' generator: every number once per 37 spins."""
    return np.concatenate([rng.permutation(N) for _ in range(n // N + 1)])[:n]


def sticky(n, p=0.12):
    """Repeats one of the last 6 results with probability p, else uniform."""
    out = list(rng.integers(0, N, size=6))
    while len(out) < n:
        out.append(int(rng.choice(out[-6:])) if rng.random() < p else int(rng.integers(0, N)))
    return np.array(out)


w = np.ones(N)
w[17] = N / 20
cases = {
    "number 17 at ~1/20 (fair 1/37)": (marginal(w), 20000),
    "red at 55% of non-zero spins": (marginal([1 if x == 0 else (1.222 if x in E.RED else 1.0) for x in range(N)]), 20000),
    "lands ~12 pockets after the last, spread 6": (physics(12, 6), 4000),
    "lands ~12 pockets after the last, spread 3": (physics(12, 3), 2000),
    "same but direction alternates each spin": (physics(12, 3, alternate=True), 3000),
    "shuffled-bag generator": (bag, 4000),
    "repeats a recent result 12% of the time": (sticky, 20000),
}
print("[3] flawed wheels (spins until confirmed, and which kind of test caught it):")
for name, (gen, spins) in cases.items():
    ok, runs, med, fam = detect(gen, spins)
    print(f"    {name:45s} detected {ok}/{runs}, median spins = {med}, by {fam}")
