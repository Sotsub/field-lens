"""Validation and intersection over union for binary mask grids."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal


Mask = Sequence[Sequence[int]]
UnavailableReason = Literal[
    "missing_candidate", "missing_reference", "missing_both", "empty_union"
]


@dataclass(frozen=True)
class MaskIoUResult:
    """An overlap score, or a reason the score is unavailable."""

    score: float | None
    reason: UnavailableReason | None = None


def mask_iou(candidate: Mask | None, reference: Mask | None) -> MaskIoUResult:
    """Compare aligned grids of 0/1 integers or booleans.

    Pass None for a missing mask. A present mask with invalid values or
    geometry raises ValueError, even when the other mask is missing.
    """
    candidate_shape = (
        _validated_shape(candidate, "candidate") if candidate is not None else None
    )
    reference_shape = (
        _validated_shape(reference, "reference") if reference is not None else None
    )

    if candidate is None:
        if reference is None:
            return MaskIoUResult(None, "missing_both")
        return MaskIoUResult(None, "missing_candidate")
    if reference is None:
        return MaskIoUResult(None, "missing_reference")
    if candidate_shape != reference_shape:
        raise ValueError("candidate and reference masks must have the same dimensions")

    intersection = 0
    union = 0
    for candidate_row, reference_row in zip(candidate, reference):
        for candidate_pixel, reference_pixel in zip(candidate_row, reference_row):
            if candidate_pixel and reference_pixel:
                intersection += 1
            if candidate_pixel or reference_pixel:
                union += 1

    if union == 0:
        return MaskIoUResult(None, "empty_union")
    return MaskIoUResult(intersection / union)


def _validated_shape(mask: Mask, name: str) -> tuple[int, int]:
    if (
        not isinstance(mask, Sequence)
        or isinstance(mask, (str, bytes, bytearray))
        or not mask
    ):
        raise ValueError(f"{name} mask must be a non-empty grid")

    width = 0
    for row_number, row in enumerate(mask, start=1):
        if (
            not isinstance(row, Sequence)
            or isinstance(row, (str, bytes, bytearray))
            or not row
        ):
            raise ValueError(
                f"{name} mask row {row_number} must be a non-empty sequence"
            )
        if row_number == 1:
            width = len(row)
        elif len(row) != width:
            raise ValueError(
                f"{name} mask row {row_number} has {len(row)} cells, expected {width}"
            )

        for column_number, pixel in enumerate(row, start=1):
            if type(pixel) not in (int, bool) or pixel not in (0, 1):
                raise ValueError(
                    f"{name} mask row {row_number}, column {column_number} must be 0 or 1"
                )

    return len(mask), width
