#!/usr/bin/env python3
"""CP-SAT minimize repair v2 (round 6): prefix-state dedupe + weights.

Round-5 signal: mid-window CEGIS-minimize exact errors of
subset-optimal candidates fell 102808 -> 7680 as inputs grew
160 -> 256. Pushing inputs into the thousands naively blows up the
model, BUT: at window start 24, all 131072 binary inputs collapse to
only ~1073 distinct prefix states (seed202 basin). So this version

  * dedupes raw inputs by their state at the window start,
  * weights each state by how many raw inputs map to it,
  * objective = 1000 * sum(weight * adjacent violations) + changes,

so with the full input pool the objective IS the exact error count
(times 1000) plus changes -- no subset approximation. With a smaller
pool it is exact over that pool. CEGIS rounds add the incumbent's
failing inputs (raw) to the pool; distinct states grow toward the
all-inputs cap. Every incumbent is exact-judged over all 131072
inputs and the curve (states vs exact errors) is recorded.

Warm start: hints follow the previous round's last incumbent, not
just the base. Per-incumbent save + memory cap (round-3/4 lessons).

Needs ortools (.venv-sat). Example:
  ./.venv-sat/bin/python cpsat_minimize2.py \
      --base-file results/n17_size72_seed202_errors1_fresh202.json \
      --window-from 24 --window-to 48 --inputs 16384 \
      --seconds 2700 --rounds 6 --workers 2 \
      --out results/n17_cpsat_min2_seed202_mid_long.json
"""

import argparse
import json
import time
from collections import Counter

from ortools.sat.python import cp_model

from judge import error_count
from cpsat_minimize import structured_inputs, failing_inputs

N = 17


def prefix_states(base, wf, raw_inputs):
    """Dedupe raw inputs by state after base[:wf]; return weighted states."""
    counter = Counter()
    for bits in raw_inputs:
        sim = list(bits)
        for i, j in base[:wf]:
            if sim[i] > sim[j]:
                sim[i], sim[j] = sim[j], sim[i]
        counter[tuple(sim)] += 1
    return sorted(counter.items())          # [(state, weight), ...]


def all_inputs():
    return [tuple((x >> (N - 1 - w)) & 1 for w in range(N))
            for x in range(1 << N)]


class Saver(cp_model.CpSolverSolutionCallback):
    def __init__(self, base, window, L, U, out_path, meta, curve, t0):
        super().__init__()
        self.base, self.window = base, window
        self.L, self.U = L, U
        self.out_path, self.meta, self.curve, self.t0 = \
            out_path, meta, curve, t0
        self.best_exact = error_count(base, N)
        self.best_net = list(base)
        self.incumbents = 0
        self.last_net = list(base)
        self.last_objective = None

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
        rec = {
            "t_seconds": round(time.time() - self.t0, 1),
            "round": self.meta.get("current_round"),
            "raw_inputs": self.meta.get("raw_inputs"),
            "distinct_states": self.meta.get("distinct_states"),
            "objective": int(self.objective_value),
            "changed": changed,
            "exact_errors": exact,
        }
        self.curve.append(rec)
        print(f"[incumbent {self.incumbents}] states={rec['distinct_states']} "
              f"objective={rec['objective']} changed={changed} "
              f"exact_errors={exact} t={rec['t_seconds']:.0f}s", flush=True)
        if exact < self.best_exact:
            self.best_exact, self.best_net = exact, net
        self.save()

    def save(self):
        data = dict(self.meta)
        data.update({
            "best_exact_errors": self.best_exact,
            "incumbents": self.incumbents,
            "curve": self.curve,
            "network_1_based": [[a + 1, b + 1] for a, b in self.best_net],
            "last_incumbent_1_based": [[a + 1, b + 1] for a, b in self.last_net],
        })
        with open(self.out_path, "w") as f:
            json.dump(data, f, indent=1)


def solve_once(base, wf, wt, states, hint_net, args, meta, curve, t0,
               prev, round_seconds):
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
        ch = model.NewBoolVar(f"changed_{p}")
        model.Add(ch >= 1 - L[p][base[p][0]])
        model.Add(ch >= 1 - U[p][base[p][1]])
        changed.append(ch)
    if args.max_changes > 0:
        model.Add(sum(changed) <= args.max_changes)
    weighted_violations = []
    hints = []
    for p in range(wf, wt):
        hints.append((L[p][hint_net[p][0]], 1))
        hints.append((U[p][hint_net[p][1]], 1))
    for t, (state, weight) in enumerate(states):
        weight_of_state = sum(state)
        sim = list(state)
        x = []
        for w in range(N):
            v = model.NewBoolVar(f"v_{t}_0_{w}")
            model.Add(v == state[w])
            x.append(v)
        for p in range(wf, size):
            y = list(x)
            if p < wt:
                # Linear encoding: y_w >= x_w - L_w (only wire a may
                # drop), y_w <= x_w + U_w (only wire b may rise), and
                # sum(y) == weight. Together these force y to be exactly
                # the comparator output (checked case by case on
                # x_a, x_b). No element constraints, no products.
                y = [model.NewBoolVar(f"v_{t}_{p+1}_{w}") for w in range(N)]
                for w in range(N):
                    model.Add(y[w] >= x[w] - L[p][w])
                    model.Add(y[w] <= x[w] + U[p][w])
                model.Add(sum(y) == weight_of_state)
                nxt = list(sim)
                i, j = hint_net[p]
                if nxt[i] > nxt[j]:
                    nxt[i], nxt[j] = nxt[j], nxt[i]
                for w in range(N):
                    hints.append((y[w], nxt[w]))
                sim = nxt
            else:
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
            weighted_violations.append(weight * v)

    for var, val in hints:
        model.AddHint(var, val)
    for p, ch in zip(range(wf, wt), changed):
        model.AddHint(ch, 0 if hint_net[p] == base[p] else 1)
    model.Minimize(1000 * sum(weighted_violations) + sum(changed))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = round_seconds
    solver.parameters.num_search_workers = args.workers
    solver.parameters.max_memory_in_mb = args.max_memory_mb
    solver.parameters.random_seed = args.seed
    if getattr(args, "fixed_search", False):
        # Decision strategy (round 7): decide comparator wires first,
        # hinted wire (value 1) preferred; CP-SAT still proves bounds.
        vars_ = []
        for p in range(wf, wt):
            vars_.extend(L[p]); vars_.extend(U[p])
        model.AddDecisionStrategy(
            vars_, cp_model.CHOOSE_FIRST, cp_model.SELECT_MAX_VALUE)
        solver.parameters.search_branching = cp_model.FIXED_SEARCH

    print(f'[build] model built t={time.time()-t0:.0f}s', flush=True)
    saver = Saver(base, (wf, wt), L, U, args.out, meta, curve, t0)
    if prev is not None:
        saver.best_exact = prev.best_exact
        saver.best_net = prev.best_net
        saver.incumbents = prev.incumbents
        saver.last_net = prev.last_net
    saver.save()
    status = solver.Solve(model, saver)
    return status, saver


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-file", required=True)
    ap.add_argument("--window-from", type=int, required=True)
    ap.add_argument("--window-to", type=int, required=True)
    ap.add_argument("--inputs", type=int, default=16384,
                    help="structured raw inputs; 131072 = all inputs")
    ap.add_argument("--max-changes", type=int, default=12)
    ap.add_argument("--seconds", type=float, default=2700)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--max-memory-mb", type=int, default=1800)
    ap.add_argument("--rounds", type=int, default=6)
    ap.add_argument("--cegis-add", type=int, default=512)
    ap.add_argument("--fixed-search", action="store_true",
                    help="decision strategy on comparator wires + FIXED_SEARCH")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    base = [(a - 1, b - 1) for a, b in
            json.load(open(args.base_file))["network_1_based"]]
    wf, wt = args.window_from, args.window_to
    if args.inputs >= (1 << N):
        raw = all_inputs()
    else:
        raw = structured_inputs(args.inputs, args.seed)
    raw_set = set(raw)
    print(f"base exact errors={error_count(base, N)} window=[{wf},{wt}) "
          f"raw_inputs={len(raw)} max_changes={args.max_changes}",
          flush=True)

    meta = {
        "method": "CP-SAT minimize v2: prefix-state dedupe + multiplicity "
                  "weights, objective 1000*weighted violations + changes "
                  "(exact over pool; exact overall when pool=all inputs), "
                  "mutable window, CEGIS failing-input rounds, warm hint "
                  "from previous incumbent, exact-checked incumbents",
        "seed_source": "own construction (Batcher shrink basin; "
                       "no published network)",
        "base_file": args.base_file,
        "window": [wf, wt],
        "max_changes": args.max_changes,
        "seconds_budget": args.seconds,
        "workers": args.workers,
        "fixed_search": bool(args.fixed_search),
        "rounds": args.rounds,
    }
    t0 = time.time()
    curve = []
    saver = None
    hint_net = list(base)
    status = cp_model.UNKNOWN
    for rnd in range(args.rounds):
        remaining = args.seconds - (time.time() - t0)
        if remaining <= 5 or (saver is not None and saver.best_exact == 0):
            break
        states = prefix_states(base, wf, raw)
        meta.update({"current_round": rnd, "raw_inputs": len(raw),
                     "distinct_states": len(states)})
        if rnd == 0 and args.rounds > 1 and len(raw) < (1 << N):
            round_seconds = remaining * 0.4
        else:
            round_seconds = remaining / (args.rounds - rnd)
        print(f"[round {rnd}] raw={len(raw)} distinct_states={len(states)} "
              f"budget={round_seconds:.0f}s", flush=True)
        status, saver = solve_once(base, wf, wt, states, hint_net, args,
                                   meta, curve, t0, saver, round_seconds)
        hint_net = list(saver.last_net)
        if saver.best_exact == 0:
            break
        fails = failing_inputs(saver.last_net, cap=args.cegis_add)
        new = [f for f in fails if f not in raw_set]
        print(f"[cegis] failing sample={len(fails)} new raw inputs={len(new)}",
              flush=True)
        if not new:
            if len(raw) >= (1 << N):
                break
            extra = structured_inputs(min(len(raw) * 2, 1 << N),
                                      args.seed + rnd + 1)
            new = [f for f in extra if f not in raw_set]
            print(f"[cegis] growing structured pool by {len(new)}",
                  flush=True)
            if not new:
                break
        raw.extend(new)
        raw_set.update(new)
    elapsed = time.time() - t0
    meta["status"] = cp_model.CpSolver().StatusName(status)
    meta["seconds_actual"] = round(elapsed, 1)
    meta["raw_inputs_final"] = len(raw)
    if saver is not None:
        saver.meta = meta
        saver.save()
    print(f"[done] status={meta['status']} "
          f"incumbents={saver.incumbents if saver else 0} "
          f"best_exact_errors={saver.best_exact if saver else '?'} "
          f"{elapsed:.0f}s -> {args.out}", flush=True)


if __name__ == "__main__":
    main()
