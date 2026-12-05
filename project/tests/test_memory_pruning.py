import unittest
from types import SimpleNamespace

import core.memory_zone as memory_zone_module
from core.memory_zone import MemoryZone


class GenerationPruningContractTests(unittest.TestCase):
    def test_generation_pruning_policy_is_factored_and_configurable(self):
        self.assertEqual(
            getattr(memory_zone_module, "DEFAULT_MAX_AGE_GENERATIONS", None),
            60,
        )
        helper = getattr(memory_zone_module, "prune_memory_by_generation", None)
        self.assertTrue(callable(helper), "generation pruning helper is missing")

        zone = MemoryZone()
        old = SimpleNamespace(sid="old", tags=["old"], score=1.0)
        fresh = SimpleNamespace(sid="fresh", tags=["fresh"], score=1.0)
        zone.store(old, current_gen=0)
        zone.store(fresh, current_gen=50)

        helper(zone, current_generation=61)

        self.assertNotIn("old", zone.pool)
        self.assertIn("fresh", zone.pool)

    def test_pruning_methods_report_removed_count(self):
        zone = MemoryZone()
        low = SimpleNamespace(sid="low", tags=["low"], score=0.1)
        high = SimpleNamespace(sid="high", tags=["high"], score=0.9)
        zone.store(low, current_gen=0)
        zone.store(high, current_gen=50)

        self.assertEqual(zone.prune_by_score(min_score=0.3), 1)
        self.assertEqual(zone.prune_by_generation(current_gen=111, max_age=60), 1)

        empty = MemoryZone()
        self.assertEqual(empty.prune_by_score(min_score=0.3), 0)
        self.assertEqual(empty.prune_by_generation(current_gen=1, max_age=60), 0)
        self.assertEqual(empty.prune_by_similarity(threshold=0.9), 0)


class TagSimilarityContractTests(unittest.TestCase):
    @staticmethod
    def old_similarity(left, right):
        return len(set(left) & set(right)) / max(len(set(left) | set(right)), 1)

    def test_reactivation_and_pruning_match_reference(self):
        from itertools import product

        tag_lists = [[], ["a"], ["a", "a"], ["b"], ["a", "b"], ["b", "c"]]
        for inputs in product(tag_lists, repeat=3):
            entries = [
                SimpleNamespace(sid=str(i), tags=tags, score=1.0)
                for i, tags in enumerate(inputs)
            ]
            for threshold in (0.0, 0.3, 0.5, 0.9, 1.0, 1.1, float("nan")):
                zone = MemoryZone()
                for entry in entries:
                    zone.store(entry)
                for trigger in tag_lists:
                    expected = [
                        s for s in entries
                        if self.old_similarity(s.tags, trigger) >= threshold
                    ]
                    actual = zone.reactivate_candidates(trigger, threshold)
                    self.assertEqual([id(s) for s in actual], [id(s) for s in expected])
                expected_unique = []
                for s in entries:
                    if all(self.old_similarity(s.tags, u.tags) < threshold
                           for u in expected_unique):
                        expected_unique.append(s)
                self.assertEqual(zone.prune_by_similarity(threshold),
                                 len(entries) - len(expected_unique))
                self.assertEqual(list(zone.pool), [s.sid for s in expected_unique])
                self.assertEqual([id(s) for s in zone.pool.values()],
                                 [id(s) for s in expected_unique])

    def test_tag_iteration_once_per_candidate_and_no_stale_cache(self):
        class CountingTags(list):
            def __init__(self, values):
                super().__init__(values)
                self.iterations = 0

            def __iter__(self):
                self.iterations += 1
                return super().__iter__()

        zone = MemoryZone()
        entries = [
            SimpleNamespace(sid=str(i), tags=CountingTags([str(i)]), score=1.0)
            for i in range(64)
        ]
        for entry in entries:
            zone.store(entry)
        trigger = CountingTags(["0"])
        self.assertEqual(zone.reactivate_candidates(trigger), [entries[0]])
        self.assertEqual(trigger.iterations, 1)
        self.assertEqual(sum(s.tags.iterations for s in entries), 64)
        for entry in entries:
            entry.tags.iterations = 0
        self.assertEqual(zone.prune_by_similarity(), 0)
        self.assertEqual(sum(s.tags.iterations for s in entries), 64)
        entries[1].tags[:] = ["0"]
        self.assertEqual(zone.reactivate_candidates(trigger), entries[:2])
        self.assertEqual(zone.prune_by_similarity(), 1)
        self.assertNotIn("1", zone.pool)
        empty = MemoryZone()
        before = trigger.iterations
        self.assertEqual(empty.reactivate_candidates(trigger), [])
        self.assertEqual(trigger.iterations, before)


if __name__ == "__main__":
    unittest.main()
