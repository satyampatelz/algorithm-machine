"""Judge: exact error counting for a sorting network.

A sorting network is a fixed list of comparators (i, j), 0-based inside
the code, 1-based in everything shown to Satyam. One comparator means:
compare the values on wires i and j, put the smaller on wire i and the
larger on wire j.

By the 0-1 principle, a comparator network sorts every input if and
only if it sorts every binary (0/1) input. So the judge checks all
2**n binary inputs exactly -- this is a complete check, not sampling.

Bit-parallel trick: each wire carries one big integer whose bit x is
the value on that wire for binary input number x. A comparator (i, j)
then becomes AND (smaller value) and OR (larger value) on big
integers, so thousands of inputs are checked in one operation.

errors = number of (adjacent wire pair, binary input) places where the
output is still unsorted. errors == 0 means the network is correct.

score = errors * 1000 + size   (first be correct, then be small)
"""

from functools import lru_cache


@lru_cache(maxsize=None)
def initial_masks(n):
    """Wire masks before any comparator runs.

    Bit x of mask[wire] is the bit of x that sits on that wire.
    Wire 0 is the most significant bit, so sorted output reads
    0,0,...,0,1,1,...,1 from wire 0 to wire n-1.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    masks = []
    for wire in range(n):
        mask = 0
        shift = n - 1 - wire
        for x in range(1 << n):
            if (x >> shift) & 1:
                mask |= 1 << x
        masks.append(mask)
    return tuple(masks)


def error_count(network, n):
    """Exact number of unsorted output places over all binary inputs."""
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    masks = list(initial_masks(n))
    for i, j in network:
        if i == j or not (0 <= i < n and 0 <= j < n):
            raise ValueError(f"bad comparator {(i, j)} for n={n}")
        a, b = masks[i], masks[j]
        masks[i] = a & b  # smaller value goes to wire i
        masks[j] = a | b  # larger value goes to wire j
    errors = 0
    for k in range(n - 1):
        # Sorted means: wherever wire k has 1, wire k+1 must also have 1.
        errors += (masks[k] & ~masks[k + 1]).bit_count()
    return errors


def score(network, n):
    """Lower is better. Correctness first, then fewer comparators."""
    return error_count(network, n) * 1000 + len(network)


def is_correct(network, n):
    return error_count(network, n) == 0
