#!/usr/bin/env python3
"""CP-SAT repair with a minimize-violations objective (round 5).

Round 2-4 lesson: pure feasibility CEGIS on a subset wanders far from
the base network and candidates stay at thousands of exact errors.
This version instead MINIMIZES, over a large structured input set:

    objective = 100 * (adjacent-inversion violations on the subset)
              + (number of comparators changed from base)

inside one mutable window (early / middle / late third of the
network, rotated across runs), with a hard cap on changes. The base
network itself scores 100 (its one failing input is in the set), so
any incumbent below 100 sorts the whole subset with few changes.
Every incumbent is exact-judged over all 131072 inputs by callback
and the best exact candidate is saved immediately (per-iteration
save, memory cap: round-3/4 lessons). Only exact errors count.

Needs ortools (.venv-sat). Example:
  ./.venv-sat/bin/python cpsat_minimize.py \
      --base-file results/n17_size72_seed909_errors1_fresh909.json \
      --window-from 48 --window-to 72 --inputs 192 --seconds 480 \
      --out results/n17_cpsat_min_seed909_late.json
"""

import argparse
import json
import random
import time

from ortools.sat.python import cp_model

from judge import error_count

N = 17
FAILING = ["11111111000000000", "11111111100000000",
           "11111110111111111", "10000000011111111"]


def structured_inputs(count, seed):
    rng = random.Random(seed)
    seen, out = set(), []

    def add(v):
        v &= (1 << N) - 1
        if v not in seen:
            seen.add(v)
            out.append(tuple((v >> (N - 1 - w)) & 1 for w in range(N)))

    for s in FAILING:                       # known failing + flips first
        v = int(s, 2)
        add(v)
        for i in range(N):
            add(v ^ (1 << i))
    for i in range(N):                      # weight 1 / 16
        add(1 << i)
        add(((1 << N) - 1) ^ (1 << i))
    for s in range(N):                      # intervals
        for ln in range(1, N - s + 1):
            v = ((1 << ln) - 1) << s
            add(v)
            add(((1 << N) - 1) ^ v)
    pool = []
    for i in range(N):                      # weight 2 / 15 pool
        for j in range(i + 1, N):
            pool.append((1 << i) | (1 << j))
            pool.append(((1 << N) - 1) ^ ((1 << i) | (1 << j)))
    rng.shuffle(pool)
    for v in pool:
        if len(out) >= count:
            break
        add(v)
    while len(out) < count:                 # biased random fill
        k = rng.choice([3, 4, 5, 12, 13, 14, 8, 9])
        v = 0
        for _ in range(k):
            v |= 1 << rng.randrange(N)
        add(v)
    return out[:count]


class IncumbentSaver(cp_model.CpSolverSolutionCallback):
    def __init__(self, base, window, L, U, out_path, meta):
        super().__init__()
        self.base, self.window = base, window
        self.L, self.U = L, U
        self.out_path, self.meta = out_path, meta
        self.best_exact = error_count(base, N)
        self.best_net = list(base)
        self.incumbents = 0
        self.last_net = list(base)
        self.last_objective = None
        self.t0 = time.time()

    def on_solution_callback(self):
        self.incumbents += 1
        net = list(self.base)
        for p in range(self.window[0], self.window[1]):
            lo = next(w for w in range(N) if self.boolean_value(self.L[p][w]))
            hi = next(w for w in range(N) if self.boolean_value(self.U[p][w]))
            net[p] = (lo, hi)
        exact = error_count(net, N)
        self.last_net = net
        self.last_objective = self.objective_value
        changed = sum(1 for a, b in zip(net, self.base) if a != b)
        print(f"[incumbent {self.incumbents}] objective={self.objective_value:.0f} "
              f"changed={changed} exact_errors={exact} "
              f"t={time.time() - self.t0:.0f}s", flush=True)
        if exact < self.best_exact:
            self.best_exact, self.best_net = exact, net
        self.save(exact, changed)

    def save(self, last_exact=None, last_changed=None):
        data = dict(self.meta)
        data.update({
            "best_exact_errors": self.best_exact,
            "incumbents": self.incumbents,
            "last_incumbent_exact_errors": last_exact,
            "last_incumbent_changed": last_changed,
            "network_1_based": [[a + 1, b + 1] for a, b in self.best_net],
        })
        with open(self.out_path, "w") as f:
            json.dump(data, f, indent=1)


def failing_inputs(net, cap=48):
    """Sample of binary inputs the network fails to sort (diverse weights)."""
    from judge import initial_masks
    masks = list(initial_masks(N))
    for i, j in net:
        masks[i], masks[j] = masks[i] & masks[j], masks[i] | masks[j]
    bad = 0
    for k in range(N - 1):
        bad |= masks[k] & ~masks[k + 1]
    out, by_weight = [], {}
    while bad:
        bit = (bad & -bad).bit_length() - 1
        bad &= bad - 1
        by_weight.setdefault(bin(bit).count("1"), []).append(bit)
    # round-robin across weights for diversity
    while len(out) < cap and by_weight:
        for w in sorted(list(by_weight)):
            if by_weight[w] and len(out) < cap:
                bit = by_weight[w].pop()
                out.append(tuple((bit >> (N - 1 - x)) & 1 for x in range(N)))
            if not by_weight[w]:
                del by_weight[w]
    return out


def solve_once(base, wf, wt, inputs, args, meta, prev_saver, round_seconds):
    size = len(base)
    model = cp_model.CpModel()
    L = {p: [model.NewBoolVar(f"L_{p}_{w}") for w in range(N)]
         for p in range(wf, wt)}
    U = {p: [model.NewBoolVar(f"U_{p}_{w}") for w in range(N)]
         for p in range(wf, wt)}
    changed = []
    for p in range(wf, wt):
        model.Add(sum(L[p]) == 1)
        model.Add(sum(U[p]) == 1)
        model.Add(sum(w * L[p][w] for w in range(N)) <
                  sum(w * U[p][w] for w in range(N)))
        model.AddHint(L[p][base[p][0]], 1)
        model.AddHint(U[p][base[p][1]], 1)
        ch = model.NewBoolVar(f"changed_{p}")
        model.Add(ch >= 1 - L[p][base[p][0]])
        model.Add(ch >= 1 - U[p][base[p][1]])
        changed.append(ch)
    model.Add(sum(changed) <= args.max_changes)
    a_idx = {p: model.NewIntVar(0, N - 1, f"a_{p}") for p in range(wf, wt)}
    b_idx = {p: model.NewIntVar(0, N - 1, f"b_{p}") for p in range(wf, wt)}
    for p in range(wf, wt):
        model.Add(a_idx[p] == sum(w * L[p][w] for w in range(N)))
        model.Add(b_idx[p] == sum(w * U[p][w] for w in range(N)))

    violations = []
    hints = []          # full base-network hint: solver starts at base
    for t, bits in enumerate(inputs):
        sim = list(bits)
        for i, j in base[:wf]:
            if sim[i] > sim[j]:
                sim[i], sim[j] = sim[j], sim[i]
        prefix = list(bits)                  # concrete fixed prefix
        for i, j in base[:wf]:
            if prefix[i] > prefix[j]:
                prefix[i], prefix[j] = prefix[j], prefix[i]
        x = []
        for w in range(N):
            v = model.NewBoolVar(f"v_{t}_0_{w}")
            model.Add(v == prefix[w])
            hints.append((v, prefix[w]))
            x.append(v)
        for p in range(wf, size):
            y = list(x)
            if p < wt:                       # mutable comparator
                xa = model.NewBoolVar(f"xa_{t}_{p}")
                xb = model.NewBoolVar(f"xb_{t}_{p}")
                model.AddElement(a_idx[p], x, xa)
                model.AddElement(b_idx[p], x, xb)
                hints.append((xa, sim[base[p][0]]))
                hints.append((xb, sim[base[p][1]]))
                y = [model.NewBoolVar(f"v_{t}_{p+1}_{w}") for w in range(N)]
                for w in range(N):
                    model.Add(y[w] >= x[w] - L[p][w])
                    model.Add(y[w] <= x[w] + U[p][w])
                    model.Add(y[w] >= U[p][w] + xa - 1)
                    model.Add(y[w] <= xb + 1 - L[p][w])
                model.Add(sum(y) == sum(x))
                nxt = list(sim)
                i, j = base[p]
                if nxt[i] > nxt[j]:
                    nxt[i], nxt[j] = nxt[j], nxt[i]
                for w in range(N):
                    hints.append((y[w], nxt[w]))
                sim = nxt
            else:                            # fixed comparator (i, j)
                i, j = base[p]
                lo = model.NewBoolVar(f"lo_{t}_{p}")
                hi = model.NewBoolVar(f"hi_{t}_{p}")
                model.Add(lo <= x[i]); model.Add(lo <= x[j])
                model.Add(lo >= x[i] + x[j] - 1)
                model.Add(hi >= x[i]); model.Add(hi >= x[j])
                model.Add(hi <= x[i] + x[j])
                y[i], y[j] = lo, hi
                nxt = list(sim)
                if nxt[i] > nxt[j]:
                    nxt[i], nxt[j] = nxt[j], nxt[i]
                hints.append((lo, nxt[i])); hints.append((hi, nxt[j]))
                sim = nxt
            x = y
        for w in range(N - 1):
            v = model.NewBoolVar(f"viol_{t}_{w}")
            model.Add(v >= x[w] - x[w + 1])
            hints.append((v, 1 if sim[w] > sim[w + 1] else 0))
            violations.append(v)

    for var, val in hints:
        model.AddHint(var, val)
    for ch in changed:
        model.AddHint(ch, 0)
    model.Minimize(100 * sum(violations) + sum(changed))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = round_seconds
    solver.parameters.num_search_workers = args.workers
    solver.parameters.max_memory_in_mb = args.max_memory_mb
    solver.parameters.random_seed = args.seed

    saver = IncumbentSaver(base, (wf, wt), L, U, args.out, meta)
    if prev_saver is not None:
        saver.best_exact = prev_saver.best_exact
        saver.best_net = prev_saver.best_net
        saver.incumbents = prev_saver.incumbents
    saver.save()
    status = solver.Solve(model, saver)
    return status, saver

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-file", required=True)
    ap.add_argument("--window-from", type=int, required=True)
    ap.add_argument("--window-to", type=int, required=True)
    ap.add_argument("--inputs", type=int, default=160)
    ap.add_argument("--max-changes", type=int, default=8)
    ap.add_argument("--seconds", type=float, default=480)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--max-memory-mb", type=int, default=1536)
    ap.add_argument("--rounds", type=int, default=4)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    base = [(a - 1, b - 1) for a, b in
            json.load(open(args.base_file))["network_1_based"]]
    size = len(base)
    wf, wt = args.window_from, args.window_to
    inputs = structured_inputs(args.inputs, args.seed)
    print(f"base exact errors={error_count(base, N)} window=[{wf},{wt}) "
          f"inputs={len(inputs)} max_changes={args.max_changes}", flush=True)

    meta = {
        "method": "CP-SAT minimize 100*subset violations + changes, mutable "
                  "window, structured inputs + CEGIS failing-input rounds, "
                  "exact-checked incumbents",
        "seed_source": "own construction (Batcher shrink basin; no published network)",
        "base_file": args.base_file,
        "window": [wf, wt],
        "inputs": len(inputs),
        "max_changes": args.max_changes,
        "seconds_budget": args.seconds,
        "workers": args.workers,
        "rounds": args.rounds,
    }
    t0 = time.time()
    saver = None
    status = cp_model.UNKNOWN
    for rnd in range(args.rounds):
        remaining = args.seconds - (time.time() - t0)
        if remaining <= 5 or (saver is not None and saver.best_exact == 0):
            break
        # If solver has not beaten base objective yet, splitting the
        # budget only repeats hint repair: give it all remaining time.
        if saver is None or (saver.last_objective or 100) >= 100:
            round_seconds = remaining if rnd > 0 else remaining / 2
        else:
            round_seconds = remaining / (args.rounds - rnd)
        print(f"[round {rnd}] inputs={len(inputs)} budget={round_seconds:.0f}s",
              flush=True)
        status, saver = solve_once(base, wf, wt, inputs, args, meta, saver,
                                   round_seconds)
        if saver.best_exact == 0:
            break
        fails = failing_inputs(saver.last_net, cap=48)
        have = set(inputs)
        new = [f for f in fails if f not in have]
        if not new:
            if saver.incumbents <= 1:
                continue   # hint repair timed out; retry with more time
            break
        print(f"[cegis] adding {len(new)} failing inputs", flush=True)
        inputs = inputs + new
        meta["inputs"] = len(inputs)
    elapsed = time.time() - t0
    meta["status"] = cp_model.CpSolver().StatusName(status)
    meta["seconds_actual"] = round(elapsed, 1)
    saver.meta = meta
    saver.save()
    print(f"[done] status={meta['status']} incumbents={saver.incumbents} "
          f"best_exact_errors={saver.best_exact} {elapsed:.0f}s -> {args.out}",
          flush=True)


if __name__ == "__main__":
    main()
