"""Unit tests. Run: python3 -m unittest test_machine -v"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from formula import (all_pairs, batcher_network, bubble_network,
                     deletion_errors,
                     crossover, delete_random, deletion_potential,
                     from_1_based, greedy_delete_to, is_valid_network,
                     mirror_network,
                     mutate, network_depth, prune_redundant,
                     random_network, random_pair,
                     to_1_based)
from search import load_seed_file, run_shrink_session
from judge import error_count, is_correct, score
from proof import count_failing_inputs, verify_network

# Known optimal n=4 network, 5 comparators (1-based: 1-2, 3-4, 1-3, 2-4, 2-3)
NET4 = [(0, 1), (2, 3), (0, 2), (1, 3), (1, 2)]


class TestJudge(unittest.TestCase):
    def test_known_n4_network_is_correct(self):
        self.assertEqual(error_count(NET4, 4), 0)
        self.assertTrue(is_correct(NET4, 4))

    def test_removing_last_comparator_breaks_it(self):
        self.assertGreater(error_count(NET4[:-1], 4), 0)

    def test_empty_network_has_errors(self):
        self.assertGreater(error_count([], 4), 0)

    def test_judge_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            error_count([], 0)
        with self.assertRaises(ValueError):
            error_count([(0, 4)], 4)
        with self.assertRaises(ValueError):
            error_count([(1, 1)], 4)
        with self.assertRaises(ValueError):
            error_count([(-1, 2)], 4)

    def test_single_wire_network_is_correct(self):
        self.assertEqual(error_count([], 1), 0)
        self.assertTrue(is_correct([], 1))

    def test_score_prefers_correct_then_small(self):
        self.assertEqual(score(NET4, 4), 5)
        self.assertGreater(score(NET4[:-1], 4), score(NET4, 4))


class TestBatcher(unittest.TestCase):
    def test_batcher_sizes(self):
        self.assertEqual(len(batcher_network(4)), 5)
        self.assertEqual(len(batcher_network(8)), 19)
        self.assertEqual(len(batcher_network(14)), 53)
        self.assertEqual(len(batcher_network(17)), 85)

    def test_batcher_sorts(self):
        for n in (8, 14, 17):
            with self.subTest(n=n):
                self.assertEqual(error_count(batcher_network(n), n), 0)

    def test_prune_keeps_correct_and_shrinks(self):
        pruned = prune_redundant(batcher_network(17), 17)
        self.assertEqual(error_count(pruned, 17), 0)
        self.assertLess(len(pruned), 85)


class TestConstructors(unittest.TestCase):
    def test_tiny_sizes(self):
        self.assertEqual(all_pairs(1), [])
        self.assertEqual(bubble_network(1), [])
        self.assertEqual(batcher_network(1), [])
        self.assertEqual(batcher_network(2), [(0, 1)])
        self.assertEqual(all_pairs(3), [(0, 1), (0, 2), (1, 2)])

    def test_bubble_network_sorts_small_n(self):
        for n in range(2, 8):
            with self.subTest(n=n):
                net = bubble_network(n)
                self.assertEqual(len(net), n * (n - 1) // 2)
                self.assertEqual(error_count(net, n), 0)

    def test_constructors_reject_zero_wires(self):
        for fn in (all_pairs, bubble_network, batcher_network):
            with self.subTest(fn=fn.__name__):
                with self.assertRaises(ValueError):
                    fn(0)


class TestProof(unittest.TestCase):
    def test_proof_pass(self):
        passed, bad_in, bad_out = verify_network(NET4, 4)
        self.assertTrue(passed)
        self.assertIsNone(bad_in)
        self.assertIsNone(bad_out)

    def test_proof_fail_reports_input(self):
        passed, bad_in, bad_out = verify_network(NET4[:-1], 4)
        self.assertFalse(passed)
        self.assertNotEqual(bad_out, sorted(bad_in))

    def test_proof_empty_network_reports_exact_failure(self):
        passed, bad_in, bad_out = verify_network([], 2)
        self.assertFalse(passed)
        self.assertEqual(bad_in, [1, 0])
        self.assertEqual(bad_out, [1, 0])

    def test_proof_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            verify_network([], 0)
        with self.assertRaises(ValueError):
            verify_network([(0, 9)], 4)

    def test_proof_agrees_with_judge_on_batcher(self):
        for n in (8, 14):
            with self.subTest(n=n):
                net = batcher_network(n)
                passed, _, _ = verify_network(net, n)
                self.assertTrue(passed)
                self.assertEqual(error_count(net, n), 0)


class TestCountFailingInputs(unittest.TestCase):
    def test_known_counts(self):
        self.assertEqual(count_failing_inputs(NET4, 4), 0)
        self.assertEqual(count_failing_inputs([], 2), 1)
        self.assertEqual(count_failing_inputs([], 3), 4)
        self.assertGreater(count_failing_inputs(NET4[:-1], 4), 0)

    def test_zero_failing_matches_proof_pass(self):
        for n in (4, 8):
            net = batcher_network(n)
            self.assertEqual(count_failing_inputs(net, n), 0)
            self.assertTrue(verify_network(net, n)[0])


class TestConversion(unittest.TestCase):
    def test_1_based_roundtrip(self):
        self.assertEqual(to_1_based(NET4),
                         [[1, 2], [3, 4], [1, 3], [2, 4], [2, 3]])
        self.assertEqual(from_1_based(to_1_based(NET4)), NET4)


class TestConversionValidation(unittest.TestCase):
    def test_from_1_based_rejects_bad_pairs(self):
        for bad in ([[0, 2]], [[2, 2]], [[3, 1]]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    from_1_based(bad)

    def test_from_1_based_checks_wire_count_when_given(self):
        self.assertEqual(from_1_based([[1, 4]], n=4), [(0, 3)])
        with self.assertRaises(ValueError):
            from_1_based([[1, 5]], n=4)

    def test_to_1_based_rejects_bad_pairs(self):
        with self.assertRaises(ValueError):
            to_1_based([(2, 2)])


class TestV2Formula(unittest.TestCase):
    def test_mirror_of_correct_is_correct(self):
        for n in (4, 8, 14):
            net = batcher_network(n)
            self.assertEqual(error_count(mirror_network(net, n), n), 0)

    def test_mirror_preserves_errors(self):
        net = NET4[:-1]
        self.assertEqual(error_count(mirror_network(net, 4), 4),
                         error_count(net, 4))

    def test_deletion_errors_and_potential(self):
        dels = deletion_errors(NET4, 4)
        self.assertEqual(len(dels), 5)
        self.assertTrue(all(d > 0 for d in dels))  # optimal: none redundant
        self.assertGreater(deletion_potential(NET4, 4), 0)
        # A network with a redundant comparator has potential from 0.
        net = NET4 + [(0, 1)]
        self.assertEqual(min(deletion_errors(net, 4)), 0)

    def test_greedy_delete_to_size(self):
        net = greedy_delete_to(batcher_network(8), 8, 17)
        self.assertEqual(len(net), 17)

    def test_load_seed_file_roundtrip(self):
        import json
        import tempfile
        data = {"n": 4, "network_1_based": to_1_based(NET4)}
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            path = f.name
        net, loaded = load_seed_file(path, 4)
        self.assertEqual(net, NET4)
        with self.assertRaises(ValueError):
            load_seed_file(path, 8)



class TestNetworkDepth(unittest.TestCase):
    def test_known_depths(self):
        self.assertEqual(network_depth([], 4), 0)
        self.assertEqual(network_depth(NET4, 4), 3)
        self.assertEqual(network_depth(batcher_network(8), 8), 6)
        self.assertEqual(network_depth(bubble_network(4), 4), 5)

    def test_depth_rejects_invalid_network(self):
        with self.assertRaises(ValueError):
            network_depth([(0, 9)], 4)


class TestIsValidNetwork(unittest.TestCase):
    def test_accepts_real_networks(self):
        self.assertTrue(is_valid_network(NET4, 4))
        self.assertTrue(is_valid_network([], 1))

    def test_rejects_bad_networks(self):
        self.assertFalse(is_valid_network([(0, 4)], 4))
        self.assertFalse(is_valid_network([(2, 1)], 4))
        self.assertFalse(is_valid_network([(1, 1)], 4))
        self.assertFalse(is_valid_network([("a", 2)], 4))
        self.assertFalse(is_valid_network([(0, 1, 2)], 4))
        self.assertFalse(is_valid_network(NET4, 0))


class TestRandomOperators(unittest.TestCase):
    def test_random_pair_always_valid(self):
        import random
        for n in range(2, 18):
            rng = random.Random(1000 + n)
            for _ in range(300):
                i, j = random_pair(rng, n)
                self.assertTrue(0 <= i < j < n, (n, i, j))

    def test_random_pair_rejects_one_wire(self):
        import random
        with self.assertRaises(ValueError):
            random_pair(random.Random(1), 1)

    def test_mutate_crossover_delete_keep_shape(self):
        import random
        rng = random.Random(7)
        net = random_network(rng, 8, 19)
        for _ in range(100):
            child = mutate(rng, net, 8)
            self.assertEqual(len(child), len(net))
            self.assertTrue(all(0 <= i < j < 8 for i, j in child))
        self.assertEqual(len(crossover(rng, net, net)), len(net))
        self.assertEqual(len(delete_random(rng, net, 5)), len(net) - 5)
        self.assertEqual(delete_random(rng, net, 999), [])


class TestShrinkSession(unittest.TestCase):
    def test_shrink_session_saves_correct_network(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            summary = run_shrink_session(
                8, seconds=3, seed=1, workers=1, target=19,
                round_seconds=3, results_dir=td, log=lambda *a: None)
            self.assertEqual(summary["smallest_correct_size"], 19)
            self.assertTrue(os.path.exists(summary["correct_file"]))


class TestCliVerify(unittest.TestCase):
    def test_missing_file_is_clean_error_not_traceback(self):
        import cli
        from types import SimpleNamespace
        code = cli.cmd_verify(SimpleNamespace(file="no_such_file_xyz.json"))
        self.assertEqual(code, 2)

    def test_valid_file_verifies(self):
        import cli
        import json
        import tempfile
        from types import SimpleNamespace
        data = {"n": 4, "network_1_based": to_1_based(NET4)}
        with tempfile.NamedTemporaryFile(
                "w", suffix=".json", delete=False) as f:
            json.dump(data, f)
            path = f.name
        self.assertEqual(cli.cmd_verify(SimpleNamespace(file=path)), 0)


if __name__ == "__main__":
    unittest.main()
