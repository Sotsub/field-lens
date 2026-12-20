import unittest
from collections import Counter

from field_lens.photo_experiment import Example, assign_folds, compare, metrics
from field_lens.silhouettes import LABELS, Measurement


def cohort():
    rows, reviews = [], []
    for i in range(11):
        key = str(i)
        label = LABELS[i % 2]
        rows.append(dict(sample_id=key, sha256=key, label=label, plant_id="unknown",
                         lighting="unknown", duplicate_of=""))
        reviews.append(dict(sample_id=key, sha256=key, provisional_label=label,
                            disposition="development" if i == 10 else "explore"))
    return rows, reviews


class PhotoExperimentTests(unittest.TestCase):
    def test_balanced_reproducible_folds_exclude_development(self):
        rows, reviews = cohort()
        folds = assign_folds(rows, reviews, {"10"})
        self.assertNotIn("10", folds)
        self.assertEqual(folds, assign_folds(rows[::-1], reviews[::-1], {"10"}))
        for label in LABELS:
            self.assertEqual(sorted(folds[r["sample_id"]] for r in rows[:10]
                                    if r["label"] == label), list(range(5)))

    def test_insufficient_or_changed_review_fails(self):
        for changes in (dict(disposition="uncertain"), dict(sha256="stale"),
                        dict(provisional_label=LABELS[1])):
            rows, reviews = cohort()
            reviews[0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                assign_folds(rows, reviews, {"10"})

    def test_reject_development_overlap_duplicate_bytes_and_known_related_plants(self):
        for other in (2, 10):
            rows, reviews = cohort()
            rows[0]["sha256"] = reviews[0]["sha256"] = str(other)
            with self.assertRaises(ValueError):
                assign_folds(rows, reviews, {"10"})
            rows, reviews = cohort()
            rows[0]["plant_id"] = rows[other]["plant_id"] = "p"
            with self.assertRaises(ValueError):
                assign_folds(rows, reviews, {"10"})

    def test_conflicting_decisions_for_one_photo_fail(self):
        rows, reviews = cohort()
        reviews.append(dict(reviews[0], disposition="uncertain"))
        with self.assertRaisesRegex(ValueError, "conflicting review"):
            assign_folds(rows, reviews, {"10"})

    def test_predict_once_per_model_and_hold_out_scored_measurement(self):
        examples = [Example(f"{label}{i}", label, i, Measurement((x, x, x)))
                    for label, x in zip(LABELS, (0.1, 0.8)) for i in range(5)]
        examples[0] = Example("outlier", "cassava", 0, Measurement((9, 9, 9)))
        results = compare(examples)
        self.assertEqual(Counter(r["sample_id"] for r in results),
                         Counter({e.sample_id: 2 for e in examples}))
        for row in results:
            if row["sample_id"] == "outlier":
                self.assertAlmostEqual(row["cutoff"], 0)
                self.assertGreater(row["distance"], 20)
                self.assertEqual(row["prediction"], "review")
                self.assertEqual(row["reason"], "distance_above_threshold")

    def test_invalid_mask_is_reviewed_and_missing_training_support_fails(self):
        empty = Measurement(reason="empty_mask")
        examples = [Example(f"{label}{i}", label, i, Measurement((x, x, x)))
                    for label, x in zip(LABELS, (1, 2)) for i in range(5)]
        examples[0] = Example("bad", "cassava", 0, empty)
        flagged = [r for r in compare(examples) if r["sample_id"] == "bad"]
        self.assertEqual([r["reason"] for r in flagged], ["empty_mask"] * 2)
        with self.assertRaises(ValueError):
            compare(examples[:5])

    def test_review_counts_as_missed_and_all_review_is_defined(self):
        a, b = LABELS
        hits, accepted, score = metrics([(a, a), (b, "review"), (a, b)])
        self.assertEqual((hits, accepted), (1, 2))
        self.assertAlmostEqual(score, 1 / 3)
        self.assertEqual(metrics([(a, "review"), (b, "review")]), (0, 0, 0))
        with self.assertRaises(ValueError):
            metrics([(a, a)])

    def test_bad_validation_matches_can_defer_an_entire_fold(self):
        examples = []
        for label, value in zip(LABELS, (0.1, 0.9)):
            for i in range(5):
                x = 1 - value if i == 1 else value
                examples.append(Example(f"{label}{i}", label, i, Measurement((x, x, x))))
        first = [r for r in compare(examples) if r["fold"] == 1]
        self.assertEqual(len(first), 4)
        for row in first:
            self.assertEqual(row["validation_fold"], 2)
            self.assertEqual(row["cutoff"], float("-inf"))
            self.assertEqual(row["prediction"], "review")
