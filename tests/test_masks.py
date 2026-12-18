import unittest

from field_lens.masks import mask_iou


CANDIDATE = (
    (1, 1, 0),
    (0, 1, 0),
)
REFERENCE = (
    (0, 1, 1),
    (0, 1, 0),
)
BLANK = (
    (0, 0, 0),
    (0, 0, 0),
)


class TestMaskIoU(unittest.TestCase):
    def test_partial_overlap_uses_two_shared_cells_out_of_four(self):
        result = mask_iou(CANDIDATE, REFERENCE)

        self.assertEqual(result.score, 0.5)
        self.assertIsNone(result.reason)

    def test_swapping_valid_masks_preserves_iou(self):
        self.assertEqual(
            mask_iou(CANDIDATE, REFERENCE), mask_iou(REFERENCE, CANDIDATE)
        )

    def test_identical_nonblank_masks_score_one(self):
        self.assertEqual(mask_iou(CANDIDATE, CANDIDATE).score, 1.0)

    def test_disjoint_masks_score_zero(self):
        self.assertEqual(mask_iou([[1, 0]], [[0, 1]]).score, 0.0)

    def test_lists_tuples_and_boolean_pixels_are_supported(self):
        result = mask_iou([[True, False]], ((1, 0),))

        self.assertEqual(result.score, 1.0)

    def test_exactly_one_blank_mask_scores_zero_in_either_order(self):
        for candidate, reference in ((BLANK, REFERENCE), (CANDIDATE, BLANK)):
            with self.subTest(candidate=candidate):
                result = mask_iou(candidate, reference)
                self.assertEqual(result.score, 0.0)
                self.assertIsNone(result.reason)

    def test_two_blank_masks_have_an_empty_union(self):
        result = mask_iou(BLANK, BLANK)

        self.assertIsNone(result.score)
        self.assertEqual(result.reason, "empty_union")

    def test_missing_reference_has_no_score_and_a_distinct_reason(self):
        result = mask_iou(CANDIDATE, None)

        self.assertIsNone(result.score)
        self.assertEqual(result.reason, "missing_reference")

    def test_missing_candidate_has_no_score_and_a_distinct_reason(self):
        result = mask_iou(None, REFERENCE)

        self.assertIsNone(result.score)
        self.assertEqual(result.reason, "missing_candidate")

    def test_two_missing_masks_have_a_distinct_reason(self):
        result = mask_iou(None, None)

        self.assertIsNone(result.score)
        self.assertEqual(result.reason, "missing_both")

    def test_empty_or_non_grid_candidate_is_invalid(self):
        for candidate in ([], "01", b"01", {0: [1]}, 1):
            with self.subTest(candidate=candidate):
                with self.assertRaisesRegex(
                    ValueError, "candidate mask must be a non-empty grid"
                ):
                    mask_iou(candidate, REFERENCE)

    def test_empty_or_non_sequence_row_is_invalid(self):
        for candidate in (([1], []), ("10",), (b"10",), (1,)):
            with self.subTest(candidate=candidate):
                with self.assertRaisesRegex(
                    ValueError, "candidate mask row .* non-empty sequence"
                ):
                    mask_iou(candidate, REFERENCE)

    def test_ragged_reference_is_invalid(self):
        with self.assertRaisesRegex(ValueError, "reference mask row 2 .* expected 3"):
            mask_iou(CANDIDATE, ((0, 1, 1), (0, 1)))

    def test_different_dimensions_are_invalid_even_with_equal_cell_counts(self):
        references = (
            ((1, 0, 0),),
            ((1, 0), (0, 1)),
            ((1, 0), (0, 1), (0, 0)),
        )
        for reference in references:
            with self.subTest(reference=reference):
                with self.assertRaisesRegex(ValueError, "same dimensions"):
                    mask_iou(CANDIDATE, reference)

    def test_non_binary_pixels_are_invalid(self):
        for pixel in (2, -1, 1.0, "1", None):
            with self.subTest(pixel=pixel):
                with self.assertRaisesRegex(ValueError, "reference mask row 1, column 2"):
                    mask_iou([[0, 1]], [[0, pixel]])

    def test_a_present_mask_is_validated_even_if_the_other_is_missing(self):
        with self.assertRaisesRegex(ValueError, "reference mask row 1, column 1"):
            mask_iou(None, [[2]])
        with self.assertRaisesRegex(ValueError, "candidate mask row 1, column 1"):
            mask_iou([[2]], None)
