#!/usr/bin/env python3
"""Algorithm-discovery machine V2 -- command line.

Examples (run from this folder):
  python3 cli.py bench
  python3 cli.py search --n 8  --size 19 --seconds 20 --seed 1
  python3 cli.py search --n 14 --size 51 --seconds 120 --seed 1
  python3 cli.py search --n 17 --size 70 --seconds 300 --seed 1
  python3 cli.py shrink --n 17 --seconds 1800 --seed 1
  python3 cli.py verify results/n17_size70_seed1_errors0.json
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from formula import batcher_network, prune_redundant
from judge import error_count
from proof import verify_file, verify_network
from search import run_search, run_shrink_session


def cmd_bench(_args):
    print("Bench: quick self-checks")
    ok = True

    # n=4 known optimal network: 5 comparators (1-based 1-2,3-4,1-3,2-4,2-3)
    net4 = [(0, 1), (2, 3), (0, 2), (1, 3), (1, 2)]
    e = error_count(net4, 4)
    print(f"  n=4 known 5-step network: errors={e} (want 0)")
    ok &= e == 0
    e = error_count(net4[:-1], 4)
    print(f"  n=4 without last comparator: errors={e} (want >0)")
    ok &= e > 0

    for n in (8, 14, 17):
        net = batcher_network(n)
        pruned = prune_redundant(net, n)
        e = error_count(pruned, n)
        passed, _, _ = verify_network(pruned, n)
        print(f"  Batcher n={n}: size {len(net)} -> pruned {len(pruned)}, "
              f"errors={e}, proof={'PASS' if passed else 'FAIL'}")
        ok &= e == 0 and passed

    print("Bench:", "ALL OK" if ok else "FAILED")
    return 0 if ok else 1


def cmd_search(args):
    result = run_search(args.n, args.size, args.seconds,
                        seed=args.seed, workers=args.workers,
                        scratch=args.scratch, seed_file=args.seed_file,
                        tag=args.tag)
    return 0 if result["correct"] else 1


def cmd_shrink(args):
    summary = run_shrink_session(
        args.n, args.seconds, seed=args.seed, workers=args.workers,
        target=args.target, round_seconds=args.round_seconds,
        tag=args.tag)
    return 0 if summary["smallest_correct_size"] <= args.target else 1


def cmd_verify(args):
    try:
        passed, msg = verify_file(args.file)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"verify: cannot check {args.file}: {exc}")
        return 2
    print(msg)
    return 0 if passed else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("bench", help="quick self-checks")

    p = sub.add_parser("search", help="search for a sorting network")
    p.add_argument("--n", type=int, required=True, help="number of wires/inputs")
    p.add_argument("--size", type=int, required=True, help="target comparator count")
    p.add_argument("--seconds", type=float, default=60, help="time budget")
    p.add_argument("--seed", type=int, default=1, help="random seed (reproducible)")
    p.add_argument("--workers", type=int, default=None,
                   help="parallel C workers (default: up to 4)")
    p.add_argument("--scratch", action="store_true",
                   help="ignore Batcher seed, discover from bubble sort")
    p.add_argument("--seed-file", default=None,
                   help="resume from a saved results/*.json network")
    p.add_argument("--tag", default=None,
                   help="suffix for result filename, e.g. v2")

    p = sub.add_parser("shrink",
                       help="long shrink-focused session: smallest "
                            "correct network toward --target")
    p.add_argument("--n", type=int, required=True)
    p.add_argument("--seconds", type=float, default=1800,
                   help="total time budget")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=None)
    p.add_argument("--target", type=int, default=70)
    p.add_argument("--round-seconds", type=float, default=300)
    p.add_argument("--tag", default="shrinklong")

    p = sub.add_parser("verify", help="exhaustive proof check of a result file")
    p.add_argument("file", help="path to results/*.json")

    args = parser.parse_args()
    if args.command == "bench":
        return cmd_bench(args)
    if args.command == "search":
        return cmd_search(args)
    if args.command == "shrink":
        return cmd_shrink(args)
    if args.command == "verify":
        return cmd_verify(args)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
