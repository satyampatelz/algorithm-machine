#!/usr/bin/env python3
"""Crossover/mixing search between the two errors=1 size-72 basins.

Children take each comparator position from parent A or B (uniform or
segment crossover), then mutate 0-3 positions. Exact judge over all
131,072 binary inputs for every candidate. Own-construction seeds only
(the two shrink-walk basins in the repair report; no published network).

  python3 crossover_search.py --seconds 300 --seed 1
"""

import argparse
import json
import random
import time

from judge import error_count

N = 17
PAIRS = [(i, j) for i in range(N) for j in range(i + 1, N)]


def load_parents():
    with open("results/n17_size72_repair_2026-12-27.json") as f:
        data = json.load(f)
    parents = []
    for key in ("old_basin_seed7", "fresh_basin_seed202"):
        net = [(int(i) - 1, int(j) - 1)
               for i, j in data["best_size72_networks_1_based"][key]]
        parents.append(net)
    return parents


def mutate(net, rng, count):
    net = list(net)
    for _ in range(count):
        op = rng.random()
        if op < 0.7:
            net[rng.randrange(len(net))] = rng.choice(PAIRS)
        elif op < 0.9:
            a, b = rng.randrange(len(net)), rng.randrange(len(net))
            net[a], net[b] = net[b], net[a]
        else:
            a = rng.randrange(len(net))
            item = net.pop(a)
            net.insert(rng.randrange(len(net) + 1), item)
    return net


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=300)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--population", type=int, default=120)
    ap.add_argument("--out", default="results/n17_crossover_72.json")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    parents = load_parents()
    print("parents errors:", [error_count(p, N) for p in parents],
          flush=True)
    # Seed population: parents, crossovers, mutated parents.
    pop = []
    for p in parents:
        pop.append(list(p))
        for _ in range(args.population // 4):
            pop.append(mutate(p, rng, rng.randint(1, 4)))
    while len(pop) < args.population:
        a, b = parents
        pop.append([a[i] if rng.random() < 0.5 else b[i]
                    for i in range(len(a))])

    start = time.time()
    evals = 0
    scored = []
    for net in pop:
        scored.append((error_count(net, N), net))
        evals += 1
    scored.sort(key=lambda t: t[0])
    best_errors, best = scored[0]
    print(f"initial best errors={best_errors} evals={evals}", flush=True)

    generation = 0
    while time.time() - start < args.seconds and best_errors > 0:
        generation += 1
        elites = scored[:20]
        children = [net for _, net in elites[:5]]
        while len(children) < args.population:
            p1 = min(rng.sample(scored, 5))[1]
            p2 = min(rng.sample(scored, 5))[1]
            if rng.random() < 0.5:  # uniform crossover
                child = [p1[i] if rng.random() < 0.5 else p2[i]
                         for i in range(len(p1))]
            else:  # segment crossover
                a, b = sorted(rng.sample(range(len(p1)), 2))
                child = p1[:a] + p2[a:b] + p1[b:]
            child = mutate(child, rng,
                           rng.choice((0, 1, 1, 2, 2, 3)))
            children.append(child)
        scored = []
        for net in children:
            scored.append((error_count(net, N), net))
            evals += 1
        scored.sort(key=lambda t: t[0])
        if scored[0][0] < best_errors:
            best_errors, best = scored[0]
            print(f"[gen {generation}] NEW best errors={best_errors} "
                  f"evals={evals} elapsed={time.time()-start:.0f}s",
                  flush=True)
        if generation % 20 == 0:
            print(f"[gen {generation}] best={best_errors} "
                  f"pop_best={scored[0][0]} evals={evals} "
                  f"elapsed={time.time()-start:.0f}s", flush=True)

    result = {
        "n": N, "size": len(best), "errors": best_errors,
        "correct": best_errors == 0, "seed": args.seed,
        "method": "uniform/segment crossover + mutation between the two "
                  "own-construction errors=1 size-72 basins, exact judge",
        "seed_source": "own construction only (shrink-walk basins; "
                       "no published network)",
        "evals": evals, "seconds": round(time.time() - start, 1),
        "network_1_based": [[i + 1, j + 1] for i, j in best],
    }
    with open(args.out, "w") as f:
        json.dump(result, f, indent=2)
    print(f"FINAL size={len(best)} errors={best_errors} evals={evals} "
          f"seconds={result['seconds']} -> {args.out}")


if __name__ == "__main__":
    main()
