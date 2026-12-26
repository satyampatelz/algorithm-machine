#!/usr/bin/env python3
"""CP-SAT repair (CEGIS) for a near-miss sorting network.

Same job as sat_repair.py, stronger encoding: OR-Tools CP-SAT with a
linear comparator encoding. For position p with lower endpoint a and
upper endpoint b, input row x and output row y (all 0/1):

    y_w >= x_w - L[p][w]      y_w <= x_w + U[p][w]
    y_w >= U[p][w] + x_a - 1  y_w <= x_b + 1 - L[p][w]
    sum(y) == sum(x)

where L/U are endpoint indicator booleans and x_a / x_b come from
AddElement. Together these force y to be exactly the comparator output
(check the four cases for (x_a, x_b); sum preservation closes the rest).

At most --max-changes positions may differ from the base network.
CEGIS: solve on a test-input set, exact-judge the candidate over all
2^n inputs, add failing inputs, repeat.

- Candidate with exact errors=0 -> correct network (verify with proof.py).
- INFEASIBLE on a subset -> proof: no network within --max-changes of
  the base sorts even that subset.
- Timeout -> no conclusion. Never claim more than this.

Needs ortools (see .venv-sat). Example:
  .venv-sat/bin/python cpsat_repair.py --basin old_basin_seed7 \
      --max-changes 6 --seconds 600 --workers 4
"""

import argparse
import json
import os
import random
import time

from ortools.sat.python import cp_model

from judge import error_count
from sat_repair import N, failing_inputs, initial_inputs, load_base


def build_and_solve(base, inputs, max_changes, seconds, workers,
                    mutable_from=0, max_memory_mb=0):
    size = len(base)
    model = cp_model.CpModel()
    L = [[model.NewBoolVar(f"L_{p}_{w}") for w in range(N)]
         if p >= mutable_from else None for p in range(size)]
    U = [[model.NewBoolVar(f"U_{p}_{w}") for w in range(N)]
         if p >= mutable_from else None for p in range(size)]
    for p in range(mutable_from, size):
        model.Add(sum(L[p]) == 1)
        model.Add(sum(U[p]) == 1)
        model.Add(sum(w * L[p][w] for w in range(N)) <
                  sum(w * U[p][w] for w in range(N)))
        # Hint: the base network itself.
        model.AddHint(L[p][base[p][0]], 1)
        model.AddHint(U[p][base[p][1]], 1)
    # At most max_changes positions differ from base.
    changed = [model.NewBoolVar(f"changed_{p}")
               for p in range(mutable_from, size)]
    for p in range(mutable_from, size):
        model.Add(changed[p - mutable_from] >= 1 - L[p][base[p][0]])
        model.Add(changed[p - mutable_from] >= 1 - U[p][base[p][1]])
    model.Add(sum(changed) <= max_changes)

    a_idx = [model.NewIntVar(0, N - 1, f"a_{p}")
             if p >= mutable_from else None for p in range(size)]
    b_idx = [model.NewIntVar(0, N - 1, f"b_{p}")
             if p >= mutable_from else None for p in range(size)]
    for p in range(mutable_from, size):
        model.Add(a_idx[p] == sum(w * L[p][w] for w in range(N)))
        model.Add(b_idx[p] == sum(w * U[p][w] for w in range(N)))

    for t, bits in enumerate(inputs):
        # Concrete prefix: fixed comparators before mutable_from.
        prefix = list(bits)
        for i, j in base[:mutable_from]:
            if prefix[i] > prefix[j]:
                prefix[i], prefix[j] = prefix[j], prefix[i]
        x = [model.NewBoolVar(f"v_{t}_0_{w}") for w in range(N)]
        for w in range(N):
            model.Add(x[w] == prefix[w])
        for p in range(mutable_from, size):
            xa = model.NewBoolVar(f"xa_{t}_{p}")
            xb = model.NewBoolVar(f"xb_{t}_{p}")
            model.AddElement(a_idx[p], x, xa)
            model.AddElement(b_idx[p], x, xb)
            y = [model.NewBoolVar(f"v_{t}_{p+1}_{w}") for w in range(N)]
            for w in range(N):
                model.Add(y[w] >= x[w] - L[p][w])
                model.Add(y[w] <= x[w] + U[p][w])
                model.Add(y[w] >= U[p][w] + xa - 1)
                model.Add(y[w] <= xb + 1 - L[p][w])
            model.Add(sum(y) == sum(x))
            x = y
        for w in range(N - 1):
            model.Add(x[w] <= x[w + 1])

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.num_search_workers = workers
    if max_memory_mb:
        # Round-3 lesson: an uncapped model OOM-killed the process and
        # the candidate was lost. Cap solver memory instead.
        solver.parameters.max_memory_in_mb = max_memory_mb
    status = solver.Solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return status, None
    net = []
    for p in range(size):
        if p < mutable_from:
            net.append(base[p])
            continue
        lo = next(w for w in range(N) if solver.Value(L[p][w]))
        hi = next(w for w in range(N) if solver.Value(U[p][w]))
        net.append((lo, hi))
    return status, net


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--basin", default="old_basin_seed7",
                    choices=["old_basin_seed7", "fresh_basin_seed202"])
    ap.add_argument("--max-changes", type=int, default=6)
    ap.add_argument("--seconds", type=float, default=600)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    ap.add_argument("--extra-random-inputs", type=int, default=0,
                    help="add this many random half-ones test inputs")
    ap.add_argument("--mutable-from", type=int, default=0,
                    help="only positions >= this may change (smaller model)")
    ap.add_argument("--base-file", default=None,
                    help="results/*.json with network_1_based to repair "
                         "(overrides --basin; e.g. a fresh-basin net72)")
    ap.add_argument("--max-inputs", type=int, default=300,
                    help="cap on CEGIS test-input set size (memory guard)")
    ap.add_argument("--max-memory-mb", type=int, default=2048,
                    help="CP-SAT solver memory cap in MB (0 = uncapped)")
    ap.add_argument("--iter-seconds", type=float, default=0,
                    help="per-iteration solver cap (0 = whole budget)")
    ap.add_argument("--counterexamples", type=int, default=16,
                    help="counterexamples added per iteration")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    if args.base_file:
        with open(args.base_file) as f:
            net = json.load(f)["network_1_based"]
        base = [(int(i) - 1, int(j) - 1) for i, j in net]
        basin_label = os.path.splitext(
            os.path.basename(args.base_file))[0]
    else:
        base = load_base(args.basin)
        basin_label = args.basin
    print(f"base basin={basin_label} size={len(base)} "
          f"errors={error_count(base, N)} max_changes={args.max_changes}",
          flush=True)
    inputs = initial_inputs(base, rng)
    seen = set(inputs)
    while len(inputs) < 92 + args.extra_random_inputs:
        bits = [1] * rng.choice((7, 8, 9, 10)) + [0] * 10
        rng.shuffle(bits)
        bits = tuple(bits[:N])
        if bits not in seen:
            seen.add(bits)
            inputs.append(bits)
    print(f"initial test inputs: {len(inputs)}", flush=True)

    start = time.time()
    iteration = 0
    out = args.out or (f"results/n17_cpsat_repair_{basin_label}_"
                       f"chg{args.max_changes}.json")
    result = {"basin": basin_label, "base_file": args.base_file,
              "max_changes": args.max_changes,
              "mutable_from": args.mutable_from,
              "extra_random_inputs": args.extra_random_inputs,
              "max_inputs": args.max_inputs,
              "max_memory_mb": args.max_memory_mb,
              "seed_source": "own construction (near-miss net72 from "
                             "shrink walk; no published network)",
              "status": "running", "iterations": 0, "history": [],
              "best_candidate_errors": error_count(base, N),
              "best_candidate_changes": 0,
              "candidate_1_based": [[i + 1, j + 1] for i, j in base]}

    def save():
        # Per-iteration save (round-3 lesson): a timeout/OOM later must
        # not lose the best candidate found so far.
        result["seconds"] = round(time.time() - start, 1)
        tmp = out + ".tmp"
        with open(tmp, "w") as f:
            json.dump(result, f, indent=2)
        os.replace(tmp, out)

    save()
    while time.time() - start < args.seconds:
        iteration += 1
        remaining = args.seconds - (time.time() - start)
        if args.iter_seconds:
            remaining = min(remaining, args.iter_seconds)
        t0 = time.time()
        status, candidate = build_and_solve(
            base, inputs, args.max_changes, remaining, args.workers,
            mutable_from=args.mutable_from,
            max_memory_mb=args.max_memory_mb)
        print(f"[iter {iteration}] inputs={len(inputs)} "
              f"status={status} wall={time.time()-t0:.1f}s "
              f"elapsed={time.time()-start:.0f}s", flush=True)
        result["iterations"] = iteration
        result["test_inputs"] = len(inputs)
        result["history"].append(
            {"iteration": iteration, "inputs": len(inputs),
             "status": int(status),
             "wall_seconds": round(time.time() - t0, 1)})
        save()
        if status == cp_model.INFEASIBLE:
            result["status"] = "infeasible_within_max_changes"
            print(f"INFEASIBLE: no network within {args.max_changes} "
                  f"changes sorts even the {len(inputs)} test inputs.")
            break
        if candidate is None:
            result["status"] = "timeout"
            print("Solver timeout/unknown: no conclusion.")
            break
        changes = sum(1 for a, b in zip(candidate, base) if a != b)
        errors = error_count(candidate, N)
        print(f"  candidate changes={changes} exact errors={errors}",
              flush=True)
        if "best_candidate_errors" not in result or \
                errors < result["best_candidate_errors"]:
            result["best_candidate_errors"] = errors
            result["best_candidate_changes"] = changes
            result["candidate_1_based"] = [[i + 1, j + 1]
                                           for i, j in candidate]
        result["history"][-1]["candidate_changes"] = changes
        result["history"][-1]["candidate_exact_errors"] = errors
        save()
        if errors == 0:
            result["status"] = "found_correct"
            print("FOUND correct network (exact judge errors=0). "
                  "Verify independently with proof.py before claiming.")
            break
        bad = failing_inputs(candidate, cap=args.counterexamples, rng=rng)
        new = [b for b in bad if b not in inputs]
        room = args.max_inputs - len(inputs)
        if room <= 0:
            result["status"] = "input_cap_reached"
            print(f"Test-input cap {args.max_inputs} reached; stopping "
                  "before the model grows into OOM territory.")
            break
        new = new[:room]
        if not new:
            result["status"] = "stuck_no_new_counterexample"
            break
        inputs.extend(new)
        print(f"  added {len(new)} counterexamples", flush=True)
    else:
        result["status"] = "time_budget_exhausted"

    save()
    print(f"status={result['status']} seconds={result['seconds']} -> {out}")


if __name__ == "__main__":
    main()
