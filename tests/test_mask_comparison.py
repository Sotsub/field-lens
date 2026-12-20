import unittest
from collections import Counter

from field_lens.mask_comparison import MaskPair, compare_pairs, measure_pair
from field_lens.photo_experiment import Example, compare, score_masks
from field_lens.silhouettes import LABELS, Measurement


def fixtures():
    pairs = []
    for label, value in zip(LABELS, (1, 2)):
        for fold in range(5):
            growth = Measurement((value,) * 3)
            trace = Measurement((3 - value,) * 3)
            pairs.append(MaskPair(f"{label}{fold}", label, fold, growth, trace, 0.3))
    return pairs


class MaskComparisonTests(unittest.TestCase):
    def test_two_by_two_comparison_preserves_folds_and_cutoffs(self):
        pairs = fixtures()
        results = compare_pairs(pairs)
        self.assertEqual(len(results), 80)
        counts = Counter((r["sample_id"], r["method"], r["fit_mask"], r["score_mask"])
                         for r in results)
        self.assertEqual(len(counts), 80)
        for p in pairs:
            scored = [r for r in results if r["sample_id"] == p.sample_id]
            self.assertEqual({r["fold"] for r in scored}, {p.fold + 1})
            self.assertEqual({r["validation_fold"] for r in scored}, {(p.fold + 1) % 5 + 1})
            for row in scored:
                self.assertEqual(row["prediction"] == p.label, row["fit_mask"] == row["score_mask"])
                self.assertEqual(row["cutoff"], 0)

    def test_same_masks_produce_identical_decisions(self):
        pairs = [MaskPair(p.sample_id, p.label, p.fold, p.trace, p.trace, 1) for p in fixtures()]
        for row in compare_pairs(pairs):
            self.assertEqual(row["prediction"], row["provisional_label"])
            self.assertEqual(row["iou"], 1)

    def test_unusable_automatic_mask_is_counted_as_review(self):
        trace = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
        blank = [[0] * 3 for _ in range(3)]
        pair = measure_pair("bad", LABELS[0], 0, blank, trace)
        self.assertEqual(pair.iou, 0)
        self.assertEqual(pair.growth.reason, "empty_mask")
        rows = compare_pairs([pair, *fixtures()[1:]])
        bad = [r for r in rows if r["sample_id"] == "bad" and r["score_mask"] == "growth"]
        self.assertEqual(len(bad), 4)
        self.assertTrue(all(r["prediction"] == "review" and r["reason"] == "empty_mask" for r in bad))

    def test_blank_clipped_and_misaligned_traces_fail(self):
        mask = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
        for trace in ([[0] * 3] * 3, [[1] * 3] * 3, [[1]]):
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                measure_pair("bad", LABELS[0], 0, mask, trace)

    def test_unbalanced_or_repeated_pairs_fail(self):
        pairs = fixtures()
        for invalid in (pairs[:-1], [*pairs[:-1], pairs[0]]):
            with self.assertRaises(ValueError):
                compare_pairs(invalid)

    def test_alternate_scoring_source_cannot_change_original_predictions(self):
        pairs = fixtures()
        examples = [Example(p.sample_id, p.label, p.fold, p.growth) for p in pairs]
        sources = {"growth": {p.sample_id: p.growth for p in pairs},
                   "trace": {p.sample_id: p.trace for p in pairs[::-1]}}
        scored = score_masks(examples, sources)
        self.assertEqual(scored["growth"], compare(examples))
        for original, alternate in zip(scored["growth"], scored["trace"], strict=True):
            self.assertEqual(original["sample_id"], alternate["sample_id"])
            self.assertEqual(original["cutoff"], alternate["cutoff"])
            self.assertNotEqual(original["nearest"], alternate["nearest"])
        del sources["trace"][pairs[0].sample_id]
        with self.assertRaisesRegex(ValueError, "exactly one measurement"):
            score_masks(examples, sources)
