import csv
import io
import tempfile
import unittest
from contextlib import redirect_stdout
from math import inf, sqrt
from pathlib import Path

from field_lens.baseline import FIELDS, MANIFEST, load_manifest, run
from field_lens.silhouettes import Centroids, Measurement, measure, tune_cutoff


class GeometryTests(unittest.TestCase):
    def test_missing_and_blank_go_to_review(self):
        self.assertEqual(measure(None).reason, "missing_mask")
        self.assertEqual(measure([[0]]).reason, "empty_mask")

    def test_concave_l_shape_uses_cell_corners_for_solidity(self):
        mask = [[0, 0, 0, 0], [0, 1, 1, 0], [0, 1, 0, 0], [0, 0, 0, 0]]
        area, perimeter, solidity = measure(mask).values
        self.assertEqual(area, 3 / 16)
        self.assertAlmostEqual(perimeter, 8 / sqrt(3))
        self.assertAlmostEqual(solidity, 3 / 3.5)

    def test_single_pixel_and_border_contact(self):
        self.assertEqual(measure([[0,0,0], [0,1,0], [0,0,0]]).values, (1/9, 4, 1))
        self.assertEqual(measure([[1]]).reason, "clipped_leaf")

    def test_invalid_mask_uses_shared_validator(self):
        with self.assertRaises(ValueError):
            measure([[0, 1], [1]])


class ClassifierTests(unittest.TestCase):
    def setUp(self):
        self.training = [("cassava", Measurement((1, 4, 1))),
                         ("other_reference", Measurement((3, 4, 1)))]
        self.model = Centroids.fit(self.training, shape=True)

    def test_constant_axes_omitted_and_tie_reviewed(self):
        self.assertEqual(self.model.axes, [(0, 2, 1)])
        self.assertEqual(self.model.predict(Measurement((2, 4, 1))).reason, "tied_centroids")

    def test_cutoff_is_inclusive_and_quality_precedes_distance(self):
        sample = Measurement((4, 4, 1))
        self.assertEqual(self.model.predict(sample, 1).label, "other_reference")
        self.assertEqual(self.model.predict(sample, 0.9).reason, "distance_above_threshold")
        self.assertEqual(self.model.predict(measure(None)).reason, "missing_mask")
        self.assertEqual(self.model.predict(measure([[0]])).label, "review")

    def test_tuning_can_reject_everything(self):
        reversed_labels = [(self.training[1][0], self.training[0][1]),
                           (self.training[0][0], self.training[1][1])]
        self.assertEqual(tune_cutoff(self.model, reversed_labels), -inf)

    def test_equal_utility_prefers_tighter_cutoff(self):
        validation = self.training + [("cassava", Measurement((0, 4, 1))),
                                      ("cassava", Measurement((4, 4, 1)))]
        self.assertEqual(tune_cutoff(self.model, validation), 0)

    def test_reference_groups_required(self):
        with self.assertRaises(ValueError):
            Centroids.fit(self.training[:1], shape=False)
        with self.assertRaises(ValueError):
            tune_cutoff(self.model, self.training[:1])


class ManifestTests(unittest.TestCase):
    def test_frozen_assignments_and_disjoint_plants(self):
        samples = load_manifest()
        groups = {split: {s.plant_id for s in samples if s.split == split}
                  for split in ("train", "validation", "test")}
        self.assertEqual(groups, {"train": {"c1","c2","o1","o2"},
                                  "validation": {"c3","o3","o4"},
                                  "test": {"c4","o5","u1"}})
        self.assertEqual(len(samples), 12)
        self.assertTrue(all(s.split == "test" for s in samples if s.lighting == "shade"))

    def test_invalid_manifest_rows_fail_and_missing_path_is_reviewable(self):
        with MANIFEST.open(newline="") as stream:
            rows = list(csv.DictReader(stream))
        with tempfile.NamedTemporaryFile(dir=MANIFEST.parents[2], delete=False) as temp:
            path = Path(temp.name)
        self.addCleanup(path.unlink)

        def write(changes):
            with path.open("w", newline="") as stream:
                writer = csv.DictWriter(stream, FIELDS)
                writer.writeheader()
                edited = [dict(row, mask_path="") for row in rows]
                edited[0].update(changes)
                writer.writerows(edited)

        write({})
        self.assertEqual(load_manifest(path)[0].measurement.reason, "missing_mask")
        cases = [({"plant_id":"c3"}, "crosses splits"),
                 ({"lighting":"shade"}, "belong in test"),
                 ({"label":"unfamiliar"}, "belong in test"),
                 ({"sample_id":"s02"}, "duplicate"),
                 ({"mask_path":"../outside"}, "within the fixture"),
                 ({"mask_path":"absent.txt"}, "unreadable")]
        for changes, message in cases:
            with self.subTest(changes=changes):
                write(changes)
                with self.assertRaisesRegex(ValueError, message):
                    load_manifest(path)

    def test_end_to_end_reports_both_results_and_challenge_failure(self):
        output = io.StringIO()
        with redirect_stdout(output):
            run()
        report = output.getvalue()
        self.assertIn("all: macro F1=0.333, coverage=4/4", report)
        self.assertIn("all: macro F1=1.000, coverage=4/4", report)
        self.assertIn("test s12 unfamiliar cassava", report)
