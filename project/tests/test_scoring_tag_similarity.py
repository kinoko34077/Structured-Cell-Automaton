import math
import unittest

from core import Cell, Syntax
from engine.scoring import evaluate_syntax


class ScoringTagSimilarityTests(unittest.TestCase):
    def test_scoring_matches_previous_formula(self):
        from itertools import product

        tag_lists = [[], ["a"], ["a", "a"], ["b"], ["a", "b"], ["b", "c"]]
        for candidate, left, right in product(tag_lists, repeat=3):
            cells = {"c": Cell(id="c", position=(0, 0), activation=0.75, meaning_tags=candidate)}
            syntax = Syntax(sid="new", cell_ids=["missing", "c"])
            memory = [Syntax(sid="1", cell_ids=[], tags=left), Syntax(sid="2", cell_ids=[], tags=right)]
            tags = set(candidate)
            for pool in ([], memory):
                overlap = max((len(set(s.tags) & tags) / max(len(set(s.tags) | tags), 1)
                               for s in pool), default=0.0)
                expected = (0.4 * 0.75 + 0.3 * len(tags)
                            + 0.2 * math.exp(-((1 - 5) ** 2) / 4.0)
                            + 0.1 * (1.0 - overlap))
                self.assertEqual(evaluate_syntax(syntax, cells, pool), expected)
                self.assertEqual(syntax.score, expected)

        missing = Syntax(sid="missing", cell_ids=["absent"], score=0.8)
        self.assertEqual(evaluate_syntax(missing, {}), 0.0)
        self.assertEqual(missing.score, 0.8)

    def test_memory_tags_are_read_once_per_comparison_and_not_cached(self):
        class CountingTags(list):
            def __init__(self, values):
                super().__init__(values)
                self.iterations = 0

            def __iter__(self):
                self.iterations += 1
                return super().__iter__()

        cells = {"c": Cell(id="c", position=(0, 0), activation=0.5, meaning_tags=["a", "b"])}
        syntax = Syntax(sid="new", cell_ids=["c"])
        memory = [Syntax(sid=str(i), cell_ids=[], tags=CountingTags([str(i)]))
                  for i in range(64)]
        original = evaluate_syntax(syntax, cells, memory)
        self.assertEqual(sum(s.tags.iterations for s in memory), 64)
        for s in memory:
            s.tags.iterations = 0
        memory[0].tags[:] = ["a", "b"]
        updated = evaluate_syntax(syntax, cells, memory)
        self.assertAlmostEqual(original - updated, 0.1)
        self.assertEqual(sum(s.tags.iterations for s in memory), 64)
