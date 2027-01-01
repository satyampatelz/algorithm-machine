"""Formula: what a sorting network looks like and how to change it.

Inside the code a network is a list of (i, j) tuples, 0-based, i < j.
Everything shown to Satyam (files, printouts) is 1-based: wire numbers
1..n. to_1_based / from_1_based convert between the two.
"""

import random

from judge import error_count


def to_1_based(network):
    out = []
    for i, j in network:
        if not (0 <= i < j):
            raise ValueError(f"bad 0-based comparator {(i, j)}")
        out.append([i + 1, j + 1])
    return out


def from_1_based(pairs, n=None):
    """Convert 1-based pairs to 0-based, rejecting impossible wires.

    Pass n to also reject comparators past the last wire, so a saved
    file for the wrong problem size fails loudly instead of silently.
    """
    out = []
    for i, j in pairs:
        i, j = int(i), int(j)
        if not (1 <= i < j):
            raise ValueError(f"bad 1-based comparator {(i, j)}")
        if n is not None and j > n:
            raise ValueError(f"comparator {(i, j)} past last wire n={n}")
        out.append((i - 1, j - 1))
    return out


def format_network(network):
    """Human-readable 1-based form, e.g. '1-2, 3-4, 1-3'."""
    return ", ".join(f"{i + 1}-{j + 1}" for i, j in network)


def all_pairs(n):
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    return [(i, j) for i in range(n) for j in range(i + 1, n)]


def is_valid_network(network, n):
    """True when every comparator is a real pair of wires for size n."""
    if n < 1:
        return False
    for comp in network:
        try:
            i, j = comp
        except (TypeError, ValueError):
            return False
        if isinstance(i, bool) or isinstance(j, bool):
            return False
        if not (isinstance(i, int) and isinstance(j, int)):
            return False
        if not (0 <= i < j < n):
            return False
    return True


def random_pair(rng, n):
    """A random comparator, biased toward nearby wires (those help most)."""
    if n < 2:
        raise ValueError(f"need at least 2 wires for a comparator, got {n}")
    if rng.random() < 0.55:
        d = 1 + rng.randrange(min(4, n - 1))
        i = rng.randrange(n - d)
        return (i, i + d)
    i, j = rng.sample(range(n), 2)
    return (i, j) if i < j else (j, i)


def random_network(rng, n, size):
    return [random_pair(rng, n) for _ in range(size)]


def bubble_network(n):
    """The naive human formula: bubble sort as fixed comparators."""
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    return [(i, i + 1) for end in range(n - 1, 0, -1) for i in range(end)]


def batcher_network(n):
    """Batcher odd-even mergesort network for any n.

    Built for the next power of two, then comparators touching the
    extra dummy wires are dropped. Sizes: n=8 -> 19, n=14 -> 53,
    n=17 -> 85.
    """
    if n < 1:
        raise ValueError(f"n must be at least 1, got {n}")
    p = 1
    while p < n:
        p *= 2
    net = []

    def merge(lo, length, r):
        step = r * 2
        if step < length:
            merge(lo, length, step)
            merge(lo + r, length, step)
            for i in range(lo + r, lo + length - r, step):
                net.append((i, i + r))
        else:
            net.append((lo, lo + r))

    def sort(lo, length):
        if length > 1:
            m = length // 2
            sort(lo, m)
            sort(lo + m, m)
            merge(lo, length, 1)

    sort(0, p)
    return [c for c in net if c[1] < n]


def mutate(rng, network, n):
    """Return a copy with one small random change."""
    net = list(network)
    if not net:
        return net
    op = rng.randrange(100)
    if op < 55:
        # Replace one comparator with a fresh random pair.
        net[rng.randrange(len(net))] = random_pair(rng, n)
    elif op < 80:
        # Nudge one end of one comparator by a small amount.
        p = rng.randrange(len(net))
        i, j = net[p]
        if rng.random() < 0.5:
            i += rng.choice([-2, -1, 1, 2])
        else:
            j += rng.choice([-2, -1, 1, 2])
        i = min(max(i, 0), n - 1)
        j = min(max(j, 0), n - 1)
        if i == j:
            j = (j + 1) % n
        net[p] = (i, j) if i < j else (j, i)
    elif op < 92:
        # Swap two comparators.
        a, b = rng.randrange(len(net)), rng.randrange(len(net))
        net[a], net[b] = net[b], net[a]
    else:
        # Move one comparator to a different position.
        a, b = rng.randrange(len(net)), rng.randrange(len(net))
        comp = net.pop(a)
        net.insert(b, comp)
    return net


def crossover(rng, parent1, parent2):
    """Child = first part of parent1 + rest of parent2."""
    cut = rng.randint(0, min(len(parent1), len(parent2)))
    return list(parent1[:cut]) + list(parent2[cut:])


def delete_random(rng, network, count):
    """Copy with `count` random comparators removed."""
    net = list(network)
    for _ in range(min(count, len(net))):
        net.pop(rng.randrange(len(net)))
    return net


def network_depth(network, n):
    """Parallel depth: layers needed if disjoint comparators run together.

    Size is the total comparator count; depth is how many rounds it
    takes when comparators on different wires happen at the same time.
    Greedy earliest-layer placement, which is exact for a fixed order.
    """
    if not is_valid_network(network, n):
        raise ValueError(f"not a valid network for n={n}")
    last_layer = [0] * n
    depth = 0
    for i, j in network:
        layer = max(last_layer[i], last_layer[j]) + 1
        last_layer[i] = last_layer[j] = layer
        depth = max(depth, layer)
    return depth


def mirror_network(network, n):
    """Mirror image: same order, wire i -> n-1-i (comparator dual).

    The mirror of a sorting network is also a sorting network with the
    same size and error count, so it is a free diverse restart.
    """
    return [(n - 1 - j, n - 1 - i) for i, j in network]


def deletion_errors(network, n):
    """del[d] = errors of the network with comparator d removed."""
    return [error_count(network[:d] + network[d + 1:], n)
            for d in range(len(network))]


def deletion_potential(network, n):
    """How close the network is to having a redundant comparator.

    Lower is closer. 0-ish means some comparator can be deleted with
    (almost) no new errors. Used by the shrink walk.
    """
    dels = sorted(deletion_errors(network, n))
    if not dels:
        return 0
    return dels[0] * 10 + sum(dels[:3])


def greedy_delete_to(network, n, size):
    """Delete least-damaging comparators until `size` remain.

    V1 deleted at random, which destroyed structure. Deleting the
    comparator whose removal adds the fewest errors each time keeps
    the seed as close to correct as a greedy choice can.
    """
    net = list(network)
    while len(net) > size:
        dels = deletion_errors(net, n)
        net.pop(min(range(len(net)), key=lambda d: dels[d]))
    return net


def prune_redundant(network, n):
    """Greedily remove comparators that are not needed for correctness.

    Only works on a correct network; returns a correct network that is
    no larger. Example: Batcher n=17 goes 85 -> 79.
    """
    net = list(network)
    if error_count(net, n) != 0:
        return net
    improved = True
    while improved:
        improved = False
        for d in range(len(net)):
            cand = net[:d] + net[d + 1:]
            if error_count(cand, n) == 0:
                net = cand
                improved = True
                break
    return net
