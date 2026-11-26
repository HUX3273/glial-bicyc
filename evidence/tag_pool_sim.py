"""Deterministic Tag x Pool simulation (reconstructed 2026-11-26).

The original file was lost with the ASTRO_MEM_LONG_HORIZON directory; this is a
faithful rebuild of the same six tests. Purpose: decide whether an explicit
allocation rule with a finite pool has a genuinely competitive, capacity-limited
character, or whether it collapses to an EMA / gated EMA.

Design:
    q_j  : priority of tag j at this event
    P_t  : pool available now (finite; replenished only after a delay; depleted by capture)
    allocate: sort q desc, fill greedily until P_t exhausted  -> hard capacity
    a_j in [0, q_j], sum(a) <= P_t, some a_j == 0 exactly (losers)
    W_j += a_j ; P_{t+1} = P_t - sum(a) + replenish(dt)

Run:  python docs/evidence/tag_pool_sim.py
Out:  docs/evidence/tag_pool_sim.json
"""
import json
import numpy as np

S = 64


def allocate(q, P, mode="greedy"):
    if mode == "proportional":            # soft: everyone shares -> NOT competitive
        s = q.sum()
        return P * q / s if s > 0 else np.zeros_like(q)
    a = np.zeros_like(q)                  # greedy with hard capacity
    left = P
    for j in np.argsort(-q):
        if left <= 0:
            break
        take = min(q[j], left)
        a[j] = take
        left -= take
    return a


def run(events, P0=8.0, replenish_rate=0.0, mode="greedy", tag_decay=1.0):
    W = np.zeros(S)
    P = P0
    trace, allocs = [], []
    for dt, q in events:
        P = min(P0, P + replenish_rate * dt)
        q = q * (tag_decay ** dt)
        a = allocate(q, P, mode)
        W += a
        P = max(0.0, P - a.sum())
        trace.append(P)
        allocs.append(a)
    return W, np.array(trace), np.array(allocs)


rng = np.random.default_rng(7)


def make_events(order):
    """Same two events (same q vectors), only the ORDER changes."""
    qA = np.zeros(S); qA[[3, 9, 21, 40, 55]] = [1.0, 0.8, 0.6, 0.9, 0.7]
    qB = np.zeros(S); qB[[3, 9, 21, 40, 55]] = [0.9, 0.8, 0.7, 0.6, 1.0]
    pair = [(0, qA), (0, qB)]
    return pair if order == 0 else pair[::-1]


out = {}

# F1 resource conservation
for mode in ("greedy", "proportional"):
    evs = [(0, rng.random(S)) for _ in range(20)]
    W, Ptr, A = run(evs, P0=8.0, mode=mode)
    out["F1_conservation_%s" % mode] = {
        "all_events_within_P0": bool(all(a.sum() <= 8.0 + 1e-9 for a in A)),
        "max_alloc_sum": float(max(a.sum() for a in A))}

# F2 order effect, no replenishment (one-shot exhaustion)
for mode in ("greedy", "proportional"):
    W0, _, _ = run(make_events(0), P0=3.0, mode=mode)
    W1, _, _ = run(make_events(1), P0=3.0, mode=mode)
    out["F2_order_%s" % mode] = {"L1_between_orders": float(np.abs(W0 - W1).sum()),
                                 "W_order0_sum": float(W0.sum()),
                                 "W_order1_sum": float(W1.sum())}

# F2b order effect WITH replenishment (isolates competition from exhaustion)
W0, _, _ = run([(0, make_events(0)[0][1]), (20, make_events(0)[1][1])], P0=2.0,
               mode="greedy", replenish_rate=0.05, tag_decay=np.exp(-1 / 50.0))
W1, _, _ = run([(0, make_events(1)[0][1]), (20, make_events(1)[1][1])], P0=2.0,
               mode="greedy", replenish_rate=0.05, tag_decay=np.exp(-1 / 50.0))
out["F2b_order_with_replenish"] = {
    "L1_between_orders": float(np.abs(W0 - W1).sum()),
    "W0_sum": float(W0.sum()), "W1_sum": float(W1.sum())}

# F3 tag expiry: pool MUST replenish, otherwise event 1 exhausts it and the
# tag lifetime is unobservable (this was a real bug in the first attempt).
rows = []
for dt in (0, 5, 20, 60, 200):
    evs = [(0, make_events(0)[0][1]), (dt, make_events(0)[1][1])]
    W, _, A = run(evs, P0=3.0, mode="greedy", tag_decay=np.exp(-1 / 50.0),
                  replenish_rate=0.05)
    rows.append({"dt": dt, "captured_mass": round(float(W.sum()), 4),
                 "second_event_capture": round(float(A[1].sum()), 4)})
out["F3_expiry"] = rows

# F4 pool ablation
abl = {}
for name, kw in [("finite_P3", dict(P0=3.0, replenish_rate=0.0)),
                 ("finite_P8", dict(P0=8.0, replenish_rate=0.0)),
                 ("infinite", dict(P0=1e6, replenish_rate=0.0)),
                 ("replenish_slow", dict(P0=3.0, replenish_rate=0.02)),
                 ("replenish_fast", dict(P0=3.0, replenish_rate=0.2))]:
    W, Ptr, A = run([(0, rng.random(S)) for _ in range(6)], mode="greedy", **kw)
    W2, _, _ = run([(10, rng.random(S)) for _ in range(9)], mode="greedy", **kw)
    abl[name] = {"W_sum_6events": float(W.sum()), "W_sum_9events_dt10": float(W2.sum()),
                 "zero_capture_domains_9": int((W2 == 0).sum())}
out["F4_pool_ablation"] = abl

# F5 non-reduction: can an EMA reproduce the capture pattern?
def ema_stream(events, alpha):
    s = np.zeros(S)
    for dt, q in events:
        s = (1 - alpha) * s + alpha * q
    return s


evs = [(0, rng.random(S)) for _ in range(12)]
Wtp, _, _ = run(evs, P0=6.0, mode="greedy")
best = None
for alpha in np.linspace(0.01, 0.99, 99):
    e = ema_stream(evs, alpha)
    sc = np.dot(e, Wtp) / max(np.dot(e, e), 1e-12)
    err = np.linalg.norm(Wtp - sc * e) / max(np.linalg.norm(Wtp), 1e-12)
    if best is None or err < best[1]:
        best = (float(alpha), float(err))
out["F5_reduction_ema_fit"] = {
    "best_alpha": best[0], "relative_error": best[1],
    "zero_capture_domains_tagpool": int((Wtp == 0).sum()),
    "zero_capture_domains_ema": int((ema_stream(evs, best[0]) == 0).sum())}

# F6 sparsity signature
e = ema_stream(evs, best[0])
out["F6_sparsity"] = {
    "tagpool_top10_share": float(np.sort(Wtp)[-10:].sum() / max(Wtp.sum(), 1e-12)),
    "ema_top10_share": float(np.sort(e)[-10:].sum() / max(e.sum(), 1e-12))}

if __name__ == "__main__":
    print(json.dumps(out, indent=1))
    with open("docs/evidence/tag_pool_sim.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
