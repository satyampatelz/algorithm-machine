#!/usr/bin/env python3
"""SAT repair (CEGIS) for a near-miss sorting network.

Given a size-72 network with errors=1, ask Z3 for a network that differs
from it in at most --max-changes comparator positions and sorts a growing
set of binary test inputs. After each solve, the candidate is checked with
the exact judge over ALL 2^n binary inputs; failing inputs are added as
counterexamples and the solver runs again.

- SAT + exact judge errors=0  -> correct network found (then proof.py).
- UNSAT on a subset of inputs -> no network within --max-changes of the
  base sorts even that subset: a real proof for that change radius.
- Timeout -> no conclusion either way. Never claim more than this.

Needs z3-solver (see .venv-sat). Example:
  .venv-sat/bin/python sat_repair.py --basin old_basin_seed7 \
      --max-changes 6 --seconds 600
"""

import argparse
import itertools
import json
import random
import time

import z3

from judge import error_count

N = 17


def load_base(basin):
    with open("results/n17_size72_repair_2026-12-27.json") as f:
        data = json.load(f)
    net = data["best_size72_networks_1_based"][basin]
    return [(int(i) - 1, int(j) - 1) for i, j in net]


def failing_inputs(network, cap=None, rng=None):
    """All binary inputs the network does not sort (plain simulation)."""
    bad = []
    for bits in itertools.product([0, 1], repeat=N):
        values = list(bits)
        for i, j in network:
            if values[i] > values[j]:
                values[i], values[j] = values[j], values[i]
        if values != sorted(bits):
            bad.append(bits)
    if cap is not None and len(bad) > cap:
        rng.shuffle(bad)
        bad = bad[:cap]
    return bad


def initial_inputs(base, rng, small=False):
    inputs = set(failing_inputs(base))
    if small:
        # Failing input plus a handful of block inputs: the full set makes
        # model building itself too slow in Z3.
        for ones in (8, 9):
            for start in (0, 4, 8, 12):
                bits = [0] * N
                for k in range(ones):
                    bits[(start + k) % N] = 1
                inputs.add(tuple(bits))
        return sorted(inputs)
    # Contiguous blocks of ones (rotations), the shape that tends to fail.
    for ones in (7, 8, 9, 10):
        for start in range(N):
            bits = [0] * N
            for k in range(ones):
                bits[(start + k) % N] = 1
            inputs.add(tuple(bits))
    # Random inputs biased to half ones.
    for _ in range(24):
        bits = [1] * rng.choice((8, 9)) + [0] * 9
        rng.shuffle(bits)
        inputs.add(tuple(bits[:N]))
    return sorted(inputs)


def build_solver(base, inputs, max_changes):
    """Z3 model: choose a comparator pair per position, <=max_changes
    positions may differ from base, every test input must sort."""
    size = len(base)
    solver = z3.Solver()
    # L[p][w]: wire w is the lower endpoint at position p; U: upper.
    L = [[z3.Bool(f"L_{p}_{w}") for w in range(N)] for p in range(size)]
    U = [[z3.Bool(f"U_{p}_{w}") for w in range(N)] for p in range(size)]
    for p in range(size):
        solver.add(z3.PbEq([(v, 1) for v in L[p]], 1))
        solver.add(z3.PbEq([(v, 1) for v in U[p]], 1))
        for w in range(N):
            for u in range(w + 1):
                solver.add(z3.Not(z3.And(L[p][w], U[p][u])))
    changed = []
    for p, (a, b) in enumerate(base):
        changed.append(z3.Not(z3.And(L[p][a], U[p][b])))
    solver.add(z3.PbLe([(c, 1) for c in changed], max_changes))

    for t, bits in enumerate(inputs):
        # x[w]: current value on wire w (Bool var or concrete bool).
        x = [bool(v) for v in bits]
        for p in range(size):
            y = []
            for w in range(N):
                partner_up = z3.Or([z3.And(U[p][u], x[u])
                                    for u in range(w + 1, N)] or [False])
                partner_lo = z3.Or([z3.And(L[p][u], x[u])
                                    for u in range(0, w)] or [False])
                # lower endpoint: min(x_w, partner); upper: max; else x_w
                y.append(z3.Or(
                    z3.And(x[w], z3.Not(z3.And(L[p][w],
                                               z3.Not(partner_up)))),
                    z3.And(U[p][w], partner_lo)))
            x = [z3.Bool(f"v_{t}_{p}_{w}") for w in range(N)]
            for w in range(N):
                solver.add(x[w] == y[w])
        # Sorted output: no 1 before a 0 on adjacent wires.
        for w in range(N - 1):
            solver.add(z3.Implies(x[w], x[w + 1]))
    return solver, L, U


def extract(model, L, U, base):
    net = []
    for p in range(len(base)):
        lo = next(w for w in range(N) if z3.is_true(model.eval(L[p][w])))
        hi = next(w for w in range(N) if z3.is_true(model.eval(U[p][w])))
        net.append((lo, hi))
    return net


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--basin", default="old_basin_seed7",
                    choices=["old_basin_seed7", "fresh_basin_seed202"])
    ap.add_argument("--max-changes", type=int, default=6)
    ap.add_argument("--seconds", type=float, default=600)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--small-inputs", action="store_true",
                    help="start CEGIS from ~9 inputs instead of ~92")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    base = load_base(args.basin)
    print(f"base basin={args.basin} size={len(base)} "
          f"errors={error_count(base, N)} max_changes={args.max_changes}",
          flush=True)
    inputs = initial_inputs(base, rng, small=args.small_inputs)
    print(f"initial test inputs: {len(inputs)}", flush=True)

    start = time.time()
    iteration = 0
    result = {"basin": args.basin, "max_changes": args.max_changes,
              "seed_source": "own construction (errors=1 net72 from "
                             "shrink walk; no published network)",
              "status": "unknown", "iterations": 0}
    while time.time() - start < args.seconds:
        iteration += 1
        solver, L, U = build_solver(base, inputs, args.max_changes)
        remaining_ms = int((args.seconds - (time.time() - start)) * 1000)
        solver.set("timeout", max(1000, remaining_ms))
        t0 = time.time()
        verdict = solver.check()
        dt = time.time() - t0
        print(f"[iter {iteration}] inputs={len(inputs)} verdict={verdict} "
              f"solve={dt:.1f}s elapsed={time.time()-start:.0f}s",
              flush=True)
        result["iterations"] = iteration
        result["test_inputs"] = len(inputs)
        if verdict == z3.unsat:
            result["status"] = "unsat_within_max_changes"
            print(f"UNSAT: no network within {args.max_changes} changes "
                  f"of this base sorts even the {len(inputs)} test inputs.")
            break
        if verdict != z3.sat:
            result["status"] = "timeout"
            print("Solver timeout/unknown: no conclusion.")
            break
        candidate = extract(solver.model(), L, U, base)
        changes = sum(1 for a, b in zip(candidate, base) if a != b)
        errors = error_count(candidate, N)
        print(f"  candidate changes={changes} exact errors={errors}",
              flush=True)
        result["best_candidate_errors"] = errors
        result["best_candidate_changes"] = changes
        result["candidate_1_based"] = [[i + 1, j + 1] for i, j in candidate]
        if errors == 0:
            result["status"] = "found_correct"
            print("FOUND correct network (exact judge errors=0). "
                  "Verify independently with proof.py before claiming.")
            break
        bad = failing_inputs(candidate, cap=24, rng=rng)
        new = [b for b in bad if b not in inputs]
        if not new:
            result["status"] = "stuck_no_new_counterexample"
            break
        inputs.extend(new)
        print(f"  added {len(new)} counterexamples", flush=True)
    else:
        result["status"] = "time_budget_exhausted"

    result["seconds"] = round(time.time() - start, 1)
    out = args.out or (f"results/n17_sat_repair_{args.basin}_"
                       f"chg{args.max_changes}.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print(f"status={result['status']} seconds={result['seconds']} -> {out}")


if __name__ == "__main__":
    main()
