import unittest
from importlib.util import find_spec

from field_lens.photo_pilot import pixel_metrics, pilot_grid, reference_grid, select_samples
from field_lens.segmentation import segment


class SegmentationTests(unittest.TestCase):
    def test_pixel_metrics_distinguish_extra_and_missed_pixels(self):
        result = pixel_metrics([[1, 1, 1, 0]], [[1, 0, 0, 1]])
        self.assertEqual(result["intersection_pixels"], 1)
        self.assertEqual(result["precision"], 1 / 3)
        self.assertEqual(result["recall"], 1 / 2)
        self.assertEqual(result["iou"], 1 / 4)

    def test_blank_prediction_scores_zero_with_undefined_precision(self):
        result = pixel_metrics([[0]], [[1]])
        self.assertIsNone(result["precision"])
        self.assertEqual(result["recall"], 0)
        self.assertEqual(result["iou"], 0)

    def test_blank_reference_is_invalid_for_the_traced_leaf_cohort(self):
        with self.assertRaisesRegex(ValueError, "traced leaf"):
            pixel_metrics([[1]], [[0]])

    def test_frozen_pilot_ignores_other_rows_and_sorts_ids(self):
        rows = [{"sample_id": name, "mask_path": name, "sha256": name, "duplicate_of": ""}
                for name in ("img034", "img003", "img015")]
        self.assertEqual(select_samples(rows), [rows[2], rows[0]])

    def test_incomplete_expansion_cannot_report_a_smaller_cohort(self):
        with self.assertRaisesRegex(ValueError, "exactly once"):
            select_samples([], expanded=True)

    def test_duplicate_and_unannotated_samples_are_rejected(self):
        first = dict(sample_id="img015", mask_path="a", sha256="one", duplicate_of="")
        second = dict(sample_id="img034", mask_path="b", sha256="two", duplicate_of="")
        for change in ({"sha256": "one"}, {"mask_path": ""}, {"duplicate_of": "img015"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                select_samples([first, {**second, **change}])

    def test_neutral_flat_photo_has_no_foreground(self):
        masks = segment(bytes([90, 90, 90]) * 9, 3, 3)
        for mask in masks.values():
            self.assertEqual(sum(map(sum, mask)), 0)

    def test_known_leaf_on_dark_and_light_backgrounds(self):
        expected = [[0,0,0,0], [0,1,1,0], [0,1,0,0], [0,0,0,0]]
        for background in (bytes([20]*3), bytes([240]*3)):
            rgb = b"".join(bytes([0,150,0]) if v else background for row in expected for v in row)
            with self.subTest(background=background):
                for mask in segment(rgb, 4, 4).values():
                    self.assertEqual(mask, expected)

    def test_equal_diagonal_components_keep_first_in_scan_order(self):
        leaf, dark = bytes([0,150,0]), bytes(3)
        rgb = b"".join(leaf if i in (5, 10) else dark for i in range(16))
        for mask in segment(rgb, 4, 4).values():
            self.assertEqual(sum(map(sum, mask)), 1)
            self.assertEqual(mask[1][1], 1)

    def test_green_cutoff_is_strict(self):
        self.assertEqual(segment(bytes([0,10,0]), 1, 1)["colour"], [[0]])
        self.assertEqual(segment(bytes([0,11,0]), 1, 1)["colour"], [[1]])

    def test_bad_dimensions_or_truncated_rgb(self):
        for width, height, data in ((0,1,b""), (257,1,b""), (2,2,b"abc")):
            with self.subTest(size=(width, height)), self.assertRaises(ValueError):
                segment(data, width, height)

    def test_pilot_grid_preserves_small_images_and_caps_long_side(self):
        self.assertEqual(pilot_grid((120,160)), (120,160))
        self.assertEqual(pilot_grid((1000,500)), (256,128))
        self.assertEqual(pilot_grid((1,1000)), (1,256))

    @unittest.skipUnless(find_spec("PIL"), "photo adapter requires local Pillow")
    def test_reference_alignment_binary_values_and_resampling(self):
        from PIL import Image

        mask = Image.new("L", (4, 2))
        mask.paste(255, (2, 0, 4, 2))
        self.assertEqual(reference_grid(mask, (4,2), (2,1)), [[0,1]])
        with self.assertRaisesRegex(ValueError, "dimensions"):
            reference_grid(mask, (2,4), (2,1))
        mask.putpixel((0,0), 128)
        with self.assertRaisesRegex(ValueError, "opaque black or white"):
            reference_grid(mask, (4,2), (2,1))
