"""Proof: independent exhaustive verification of a saved network.

This deliberately does NOT use the judge's bit-parallel fast path.
It simulates the network plainly, one binary input at a time, over
all 2**n binary inputs (0-1 principle). If every input comes out
sorted, the network is proven correct for all inputs.
"""

import itertools
import json


def verify_network(network, n):
    """Return (passed, failing_input, failing_output).

    network is 0-based [(i, j), ...]. failing_* are lists of 0/1,
    or None when the network passes.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    for i, j in network:
        if i == j or not (0 <= i < n and 0 <= j < n):
            raise ValueError(f"bad comparator {(i, j)} for n={n}")
    for bits in itertools.product([0, 1], repeat=n):
        values = list(bits)
        for i, j in network:
            if values[i] > values[j]:
                values[i], values[j] = values[j], values[i]
        if values != sorted(bits):
            return False, list(bits), values
    return True, None, None


def count_failing_inputs(network, n):
    """How many of the 2**n binary inputs come out unsorted.

    This counts failing inputs, unlike judge.error_count which counts
    unsorted adjacent places across inputs. Zero here is the proof.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    for i, j in network:
        if i == j or not (0 <= i < n and 0 <= j < n):
            raise ValueError(f"bad comparator {(i, j)} for n={n}")
    failing = 0
    for bits in itertools.product([0, 1], repeat=n):
        values = list(bits)
        for i, j in network:
            if values[i] > values[j]:
                values[i], values[j] = values[j], values[i]
        if values != sorted(bits):
            failing += 1
    return failing


def verify_file(path):
    """Verify a results/*.json file. Returns (passed, message)."""
    with open(path) as f:
        data = json.load(f)
    n = int(data["n"])
    network = [(int(i) - 1, int(j) - 1) for i, j in data["network_1_based"]]
    passed, bad_in, bad_out = verify_network(network, n)
    total = 1 << n
    if passed:
        msg = (f"PASS: n={n}, size={len(network)}, all {total} binary "
               f"inputs sort correctly (0-1 principle proof).")
    else:
        msg = (f"FAIL: n={n}, size={len(network)}, input "
               f"{''.join(map(str, bad_in))} gives output "
               f"{''.join(map(str, bad_out))} which is not sorted.")
    return passed, msg
