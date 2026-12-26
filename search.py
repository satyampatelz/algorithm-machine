"""Search V2: shrink walk + diverse annealing + crossover rounds.

Plan for one run (target: n wires, size comparators, time budget):
  1. Seed: Batcher network pruned of redundant comparators, or a saved
     result JSON via seed_file (resume from best-so-far).
  2. Deletion-potential shrink walk (C, mode=shrink) for a small
     slice: try to shrink the correct seed toward the target while
     staying correct (delete-and-repair + potential-guided walk).
  3. Diverse annealing rounds (C accelerator, parallel workers):
     workers start from different places (random, seed, mirror of
     seed, shrunk seed); between rounds the best networks are crossed
     over and mutated to seed the next round. Each C worker ends with
     an exhaustive single-change neighborhood polish.
  4. Evolution (Python) only for small n, where the Python judge is
     fast enough to be useful.

Everything is seeded, so the same command gives the same result.
The best network found is saved to results/ as JSON.
"""

import json
import math
import os
import random
import shutil
import subprocess
import time

from formula import (batcher_network, bubble_network, crossover,
                     delete_random, from_1_based, greedy_delete_to,
                     mirror_network, mutate, prune_redundant,
                     random_network, to_1_based)
from judge import error_count

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS_DIR = os.path.join(HERE, "results")
C_SOURCE = os.path.join(HERE, "fast_search.c")
C_BINARY = os.path.join(HERE, "fast_search")


# ----------------------------------------------------------------------
# Evolution (Python)
# ----------------------------------------------------------------------
def evolve(rng, n, size, seconds, seed_networks):
    """Genetic search at fixed size. Returns (best_network, best_errors, evals)."""
    deadline = time.time() + seconds
    pop_size = 60
    population = []
    for net in seed_networks:
        net = list(net)
        while len(net) > size:
            net = delete_random(rng, net, 1)
        while len(net) < size:
            net = net + [random_network(rng, n, 1)[0]]
        population.append(net)
    while len(population) < pop_size:
        base = seed_networks[rng.randrange(len(seed_networks))]
        child = delete_random(rng, base, max(0, len(base) - size))
        while len(child) < size:
            child = child + [random_network(rng, n, 1)[0]]
        for _ in range(rng.randint(0, 6)):
            child = mutate(rng, child, n)
        population.append(child)

    evals = 0
    scored = []
    for net in population:
        scored.append((error_count(net, n), net))
        evals += 1
    scored.sort(key=lambda t: t[0])
    best_errors, best = scored[0]

    while time.time() < deadline and best_errors > 0:
        elites = [net for _, net in scored[:10]]
        new_population = list(elites)
        while len(new_population) < pop_size:
            p1 = min(rng.sample(scored, 5))[1]
            p2 = min(rng.sample(scored, 5))[1]
            child = crossover(rng, p1, p2)
            for _ in range(rng.randint(1, 3)):
                child = mutate(rng, child, n)
            new_population.append(child)
        scored = []
        for net in new_population:
            scored.append((error_count(net, n), net))
            evals += 1
        scored.sort(key=lambda t: t[0])
        if scored[0][0] < best_errors:
            best_errors, best = scored[0]
    return list(best), best_errors, evals


# ----------------------------------------------------------------------
# Annealing (Python fallback)
# ----------------------------------------------------------------------
def anneal_python(rng, n, size, seconds, start):
    deadline = time.time() + seconds
    net = delete_random(rng, start, max(0, len(start) - size))
    while len(net) < size:
        net = net + [random_network(rng, n, 1)[0]]
    cur = error_count(net, n)
    best, best_errors = list(net), cur
    evals = 1
    t_start = time.time()
    total = max(seconds, 0.001)
    T0 = 8.0 * (1 << max(0, n - 10))
    while time.time() < deadline and best_errors > 0:
        frac = min(1.0, (time.time() - t_start) / total)
        temp = math.exp(math.log(T0) * (1 - frac) + math.log(T0 / 200.0) * frac)
        cand = mutate(rng, net, n)
        e = error_count(cand, n)
        evals += 1
        if e <= cur or rng.random() < math.exp(-(e - cur) / temp):
            net, cur = cand, e
            if e < best_errors:
                best, best_errors = list(cand), e
    return best, best_errors, evals


# ----------------------------------------------------------------------
# Annealing (C accelerator, parallel workers)
# ----------------------------------------------------------------------
def ensure_c_binary():
    """Compile fast_search.c if needed. Returns binary path or None."""
    if os.path.exists(C_BINARY) and os.path.getmtime(C_BINARY) >= os.path.getmtime(C_SOURCE):
        return C_BINARY
    gcc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
    if not gcc:
        return None
    try:
        subprocess.run([gcc, "-O3", "-march=native", "-o", C_BINARY, C_SOURCE, "-lm"],
                       check=True, capture_output=True, timeout=120)
        return C_BINARY
    except Exception:
        try:
            subprocess.run([gcc, "-O2", "-o", C_BINARY, C_SOURCE, "-lm"],
                           check=True, capture_output=True, timeout=120)
            return C_BINARY
        except Exception:
            return None


def anneal_c(binary, n, size, seconds, seed, starts, workers,
             mode="anneal"):
    """Run `workers` C processes in parallel with diverse starts.

    starts: list of start networks (or None for a random start),
    cycled across workers. Returns (best, best_errors, total_evals,
    all_results) where all_results entries are
    (errors, network, shrunk_size, correct_network_or_None, evals,
     worker_seed, shrink_progress_lines). correct_network is the
    smallest correct network the shrink walk held (judge-verified).
    """
    if not isinstance(starts, list):
        starts = [starts]
    procs = []
    worker_seeds = []
    for w in range(workers):
        worker_seed = seed * 100003 + w * 7919 + 1
        worker_seeds.append(worker_seed)
        procs.append(subprocess.Popen(
            [binary, str(n), str(size), str(seconds), str(worker_seed),
             mode],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, text=True))
    # Feed every worker concurrently: communicate() in threads, so
    # workers truly run in parallel (feeding one-by-one would start
    # each worker only after the previous finished -- serial!).
    from concurrent.futures import ThreadPoolExecutor

    def feed(w):
        start = starts[w % len(starts)]
        start_text = "" if start is None else "".join(
            f"{i} {j}\n" for i, j in start)
        return procs[w].communicate(input=start_text)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        outputs = list(pool.map(feed, range(workers)))
    best, best_errors, total_evals = None, None, 0
    all_results = []
    for w, (out, err) in enumerate(outputs):
        lines = out.strip().splitlines()
        if not lines or not lines[0].startswith("RESULT"):
            continue
        fields = dict(part.split("=") for part in lines[0].split()[1:])
        evals = int(fields["evals"])
        total_evals += evals
        net, correct_net, section = [], None, "target"
        for line in lines[1:]:
            if line.startswith("CORRECT"):
                section = "correct"
                correct_net = []
                continue
            i, j = line.split()
            (net if section == "target" else correct_net).append(
                (int(i), int(j)))
        # Never trust the accelerator blindly: recount with the
        # Python judge before accepting a result.
        errors = error_count(net, n)
        if correct_net is not None and error_count(correct_net, n) != 0:
            correct_net = None  # C claimed correct, judge disagrees
        shrunk = int(fields.get("shrunk_size", size))
        progress = [ln.strip() for ln in err.splitlines()
                    if ln.startswith("SHRINK")]
        all_results.append((errors, net, shrunk, correct_net, evals,
                            worker_seeds[w], progress))
        if best_errors is None or errors < best_errors:
            best, best_errors = net, errors
    all_results.sort(key=lambda t: t[0])
    return best, best_errors, total_evals, all_results


def load_seed_file(path, n):
    """Load a saved result JSON as a seed network (1-based inside)."""
    with open(path) as f:
        data = json.load(f)
    if int(data["n"]) != n:
        raise ValueError(f"seed file is for n={data['n']}, not n={n}")
    return from_1_based(data["network_1_based"]), data


# ----------------------------------------------------------------------
# One full search run
# ----------------------------------------------------------------------
def run_search(n, size, seconds, seed=1, workers=None, scratch=False,
               seed_file=None, tag=None, log=print):
    """Search for a correct network: n wires, `size` comparators.

    scratch=True ignores the Batcher seed and starts from bubble sort.
    seed_file=<results/*.json> resumes from a saved network instead
    (labelled in the result as seed_source; a published network used
    this way must be called published-seed, never claimed as found).
    tag adds a suffix to the result filename, e.g. tag="v2".

    Returns a result dict and saves it to results/ as JSON.
    """
    if workers is None:
        workers = min(4, os.cpu_count() or 1)
    rng = random.Random(seed)
    t0 = time.time()
    deadline = t0 + seconds
    seed_source = "batcher"

    # 1. Seed construction.
    if seed_file:
        pruned, seed_data = load_seed_file(seed_file, n)
        seed_source = f"seed-file:{os.path.basename(seed_file)}"
        log(f"[seed] {seed_source}: {len(pruned)} comparators, "
            f"errors={error_count(pruned, n)}")
        seeds = [pruned, mirror_network(pruned, n)]
    elif scratch:
        pruned = bubble_network(n)
        seed_source = "scratch-bubble"
        log(f"[seed] scratch mode: bubble sort n={n}: {len(pruned)} "
            f"comparators, errors={error_count(pruned, n)}")
        seeds = [pruned]
    else:
        batcher = batcher_network(n)
        pruned = prune_redundant(batcher, n)
        log(f"[seed] Batcher n={n}: {len(batcher)} comparators, "
            f"pruned to {len(pruned)}, errors={error_count(pruned, n)}")
        seeds = [pruned, mirror_network(pruned, n), bubble_network(n)]
    total_evals = 0
    best, best_errors = None, None
    shrunk_size = len(pruned)

    def consider(net, errors):
        nonlocal best, best_errors
        if net is not None and len(net) == size and (
                best_errors is None or errors < best_errors):
            best, best_errors = list(net), errors

    if len(pruned) == size and error_count(pruned, n) == 0:
        consider(pruned, 0)
    else:
        binary = ensure_c_binary()
        # 2. Evolution only where the Python judge is fast (small n).
        if n < 14:
            evo_seconds = min(10.0, seconds * 0.15)
            if evo_seconds >= 0.5:
                net, errors, evals = evolve(rng, n, size, evo_seconds,
                                            seeds)
                total_evals += evals
                consider(net, errors)
                log(f"[evolution] best errors={errors} after {evals} evals")

        # 3. Deletion-potential shrink walk on the correct seed.
        shrunk_net = None
        if (binary and not scratch and len(pruned) > size
                and error_count(pruned, n) == 0
                and deadline - time.time() > 5):
            shrink_seconds = min((deadline - time.time()) * 0.12, 60.0)
            starts = [pruned, mirror_network(pruned, n)]
            net, errors, evals, all_res = anneal_c(
                binary, n, size, shrink_seconds, seed + 555, starts,
                workers, mode="shrink")
            total_evals += evals
            shrunk_size = min(r[2] for r in all_res) if all_res else len(pruned)
            shrunk_net = net
            consider(net, errors)
            log(f"[shrink] {shrink_seconds:.0f}s: smallest correct "
                f"size reached={shrunk_size}, best size-{size} "
                f"errors={errors}")

        # 4. Diverse annealing rounds with crossover between rounds.
        round_no = 0
        pool = []  # (errors, network) best-so-far across workers
        while deadline - time.time() > 0.5 and best_errors != 0:
            round_no += 1
            remaining = deadline - time.time()
            # Two rounds usually: first explores, second crosses over.
            round_seconds = remaining if round_no >= 2 else remaining * 0.65
            if round_no == 1:
                starts = [None, None, pruned,
                          shrunk_net if shrunk_net else mirror_network(pruned, n)]
                if seed_file:
                    starts = [pruned, mirror_network(pruned, n),
                              None, pruned]
                if scratch:
                    starts = [pruned, None, mirror_network(pruned, n), None]
            else:
                starts = []
                for k in range(workers):
                    if len(pool) >= 2 and k % 2 == 0:
                        p1 = pool[rng.randrange(min(3, len(pool)))][1]
                        p2 = pool[rng.randrange(min(3, len(pool)))][1]
                        child = crossover(rng, p1, p2)
                        for _ in range(rng.randint(1, 4)):
                            child = mutate(rng, child, n)
                        starts.append(child)
                    elif pool:
                        base = pool[k % len(pool)][1]
                        child = list(base)
                        for _ in range(rng.randint(2, 8)):
                            child = mutate(rng, child, n)
                        starts.append(child)
                    else:
                        starts.append(None)
            if binary:
                net, errors, evals, all_res = anneal_c(
                    binary, n, size, round_seconds, seed + round_no * 131,
                    starts, workers, mode="anneal")
                total_evals += evals
                consider(net, errors)
                for e, wn, *_rest in all_res:
                    pool.append((e, wn))
                pool.sort(key=lambda t: t[0])
                pool = pool[:8]
                log(f"[annealing round {round_no}] {round_seconds:.0f}s, "
                    f"{workers} workers: best errors={errors} "
                    f"(overall {best_errors})")
            else:
                log("[annealing] Python fallback (no C compiler found)")
                net, errors, evals = anneal_python(
                    rng, n, size, round_seconds, pruned)
                total_evals += evals
                consider(net, errors)
                break

    elapsed = time.time() - t0
    result = {
        "n": n,
        "size": len(best),
        "target_size": size,
        "errors": best_errors,
        "correct": best_errors == 0,
        "seed": seed,
        "scratch": scratch,
        "seed_source": seed_source,
        "shrunk_correct_size": shrunk_size,
        "workers": workers,
        "evals": total_evals,
        "seconds": round(elapsed, 2),
        "network_1_based": to_1_based(best),
    }
    os.makedirs(RESULTS_DIR, exist_ok=True)
    suffix = f"_{tag}" if tag else ""
    fname = f"n{n}_size{size}_seed{seed}_errors{best_errors}{suffix}.json"
    path = os.path.join(RESULTS_DIR, fname)
    with open(path, "w") as f:
        json.dump(result, f, indent=2)
    result["file"] = path
    log(f"[result] n={n} size={len(best)} errors={best_errors} "
        f"evals={total_evals} seconds={elapsed:.1f} -> {path}")
    if best_errors == 0:
        log("[result] CORRECT network found. Verify with: "
            f"python3 cli.py verify results/{fname}")
    else:
        log(f"[result] Not correct yet: {best_errors} unsorted places remain. "
            "No record claimed.")
    return result


# ----------------------------------------------------------------------
# Long shrink-focused session
# ----------------------------------------------------------------------
def run_shrink_session(n, seconds, seed=1, workers=None, target=70,
                       round_seconds=300.0, tag="shrinklong",
                       results_dir=None, log=print):
    """Shrink a correct network toward `target`, round after round.

    Each round runs `workers` C shrink walks in parallel from diverse
    correct starts (best-so-far, its mirror, Batcher-pruned, its
    mirror) with fresh seeds. The smallest CORRECT network found is
    kept, saved to results/ as JSON, and becomes the next round's
    main start. Also tracks the best target-size near-miss.
    Returns a summary dict; writes
    shrink_long_<date>_seed<seed>_<tag>.md/.json (seed+tag in the name
    so parallel/later sessions never overwrite an older summary).
    """
    import datetime
    if workers is None:
        workers = min(4, os.cpu_count() or 1)
    results_dir = results_dir or RESULTS_DIR
    os.makedirs(results_dir, exist_ok=True)
    binary = ensure_c_binary()
    if not binary:
        raise RuntimeError("shrink session needs the C accelerator")
    batcher = prune_redundant(batcher_network(n), n)
    best_correct = list(batcher)
    log(f"[shrink] start: Batcher-pruned correct size={len(batcher)} "
        f"target={target} budget={seconds:.0f}s workers={workers}")
    t0 = time.time()
    deadline = t0 + seconds
    rounds = []
    total_evals = 0
    best_near = None  # (errors, network)
    round_no = 0
    while time.time() < deadline and len(best_correct) > target:
        round_no += 1
        remaining = deadline - time.time()
        this_round = min(round_seconds, remaining)
        round_seed = seed + round_no * 1009
        if round_no == 1:
            starts = [best_correct, mirror_network(best_correct, n),
                      batcher, mirror_network(batcher, n)]
        else:
            # Later rounds: all workers attack the best correct
            # network (mirror + correctness-preserving shakes for
            # diversity), fresh Batcher starts proved wasteful.
            rng = random.Random(round_seed)
            starts = [best_correct, mirror_network(best_correct, n),
                      _shake_correct(rng, best_correct, n),
                      _shake_correct(rng, mirror_network(best_correct, n), n)]
        net, errors, evals, all_res = anneal_c(
            binary, n, target, this_round, round_seed, starts,
            workers, mode="shrink")
        total_evals += evals
        round_info = {"round": round_no, "seconds": round(this_round, 1),
                      "workers": []}
        for (w_errors, w_net, w_shrunk, w_correct, w_evals,
             w_seed, w_progress) in all_res:
            c_size = len(w_correct) if w_correct else None
            round_info["workers"].append({
                "seed": w_seed, "shrunk_size": w_shrunk,
                "correct_size": c_size, "target_errors": w_errors,
                "evals": w_evals, "progress": w_progress})
            log(f"[shrink r{round_no}] seed={w_seed} "
                f"correct_size={c_size} target_errors={w_errors} "
                f"evals={w_evals}")
            for ln in w_progress:
                log(f"    {ln}")
            if w_correct and len(w_correct) < len(best_correct):
                best_correct = list(w_correct)
                log(f"[shrink] NEW smallest correct: "
                    f"{len(best_correct)} comparators")
            if best_near is None or w_errors < best_near[0]:
                best_near = (w_errors, list(w_net))
        rounds.append(round_info)
        _save_correct(best_correct, n, seed, time.time() - t0, tag,
                      results_dir, log)
    elapsed = time.time() - t0
    correct_file = _save_correct(best_correct, n, seed, elapsed, tag,
                                 results_dir, log)
    near_file = None
    if best_near is not None:
        near = {"n": n, "size": len(best_near[1]),
                "target_size": target, "errors": best_near[0],
                "correct": best_near[0] == 0, "seed": seed,
                "method": "shrink-session near-miss (greedy-cut from "
                          "smallest correct)",
                "seconds": round(elapsed, 2),
                "network_1_based": to_1_based(best_near[1])}
        near_file = os.path.join(
            results_dir,
            f"n{n}_size{target}_seed{seed}_errors{best_near[0]}_{tag}.json")
        with open(near_file, "w") as f:
            json.dump(near, f, indent=2)
    summary = {
        "n": n, "target": target, "seed": seed, "workers": workers,
        "seconds": round(elapsed, 1), "total_evals": total_evals,
        "smallest_correct_size": len(best_correct),
        "best_near_miss_errors": best_near[0] if best_near else None,
        "correct_file": correct_file, "near_miss_file": near_file,
        "rounds": rounds,
    }
    date = datetime.date.today().isoformat()
    # Seed+tag in the filename: the old date-only name let a later
    # same-day session silently overwrite an earlier summary.
    stem = f"shrink_long_{date}_seed{seed}_{tag}"
    summary["summary_file"] = os.path.join(results_dir, stem + ".json")
    with open(os.path.join(results_dir, stem + ".json"), "w") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(results_dir, stem + ".md"), "w") as f:
        f.write(_shrink_summary_md(summary))
    log(f"[shrink] DONE smallest correct={len(best_correct)} "
        f"near-miss errors={summary['best_near_miss_errors']} "
        f"evals={total_evals} seconds={elapsed:.0f}")
    return summary


def _save_correct(network, n, seed, seconds, tag, results_dir, log):
    data = {"n": n, "size": len(network), "errors": 0,
            "correct": True, "seed": seed,
            "method": "deletion-potential shrink walk from "
                      "Batcher-derived correct network (own "
                      "construction, no published network)",
            "seconds": round(seconds, 2),
            "network_1_based": to_1_based(network)}
    path = os.path.join(
        results_dir, f"n{n}_correct_size{len(network)}_seed{seed}_{tag}.json")
    with open(path, "w") as f:
        json.dump(data, f, indent=2)
    return path


def _shrink_summary_md(s):
    lines = [f"# Shrink long session n={s['n']} target={s['target']}",
             "",
             f"- seed={s['seed']} workers={s['workers']} "
             f"seconds={s['seconds']} evals={s['total_evals']}",
             f"- smallest correct size: **{s['smallest_correct_size']}**",
             f"- best near-miss errors at target: "
             f"{s['best_near_miss_errors']}",
             f"- correct file: {s['correct_file']}",
             f"- near-miss file: {s['near_miss_file']}",
             ""]
    for r in s["rounds"]:
        lines.append(f"## Round {r['round']} ({r['seconds']}s)")
        for w in r["workers"]:
            lines.append(
                f"- seed={w['seed']} correct_size={w['correct_size']} "
                f"target_errors={w['target_errors']} evals={w['evals']}")
            for ln in w["progress"]:
                lines.append(f"  - {ln}")
    return "\n".join(lines) + "\n"


def _shake_correct(rng, network, n, shakes=4):
    """Random correctness-preserving mutations: diverse correct start."""
    net = list(network)
    for _ in range(shakes):
        cand = mutate(rng, net, n)
        if error_count(cand, n) == 0:
            net = cand
    return net
