"""Shape measurements and two-class baselines for small binary grids."""

from collections.abc import Iterable
from dataclasses import dataclass
from math import dist, inf, sqrt
from statistics import fmean, pstdev

from .masks import Mask, validated_shape


LABELS = ("cassava", "other_reference")


@dataclass(frozen=True)
class Measurement:
    values: tuple[float, ...] = ()
    reason: str | None = None


def _hull_area(corners):
    """Monotone-chain hull followed by the shoelace area formula."""
    points = sorted(corners)

    def chain(ordered):
        edge = []
        for x, y in ordered:
            while len(edge) >= 2:
                ax, ay = edge[-2]
                bx, by = edge[-1]
                if (bx - ax) * (y - ay) > (by - ay) * (x - ax):
                    break
                edge.pop()
            edge.append((x, y))
        return edge

    hull = chain(points)[:-1] + chain(reversed(points))[:-1]
    twice_area = sum(x * hull[i - 1][1] - y * hull[i - 1][0]
                     for i, (x, y) in enumerate(hull))
    return abs(twice_area) / 2


def measure(mask: Mask | None) -> Measurement:
    """Return coverage, scale-normalized perimeter and solidity, or a review reason."""
    if mask is None:
        return Measurement(reason="missing_mask")
    height, width = validated_shape(mask, "input")
    cells = {(x, y) for y, row in enumerate(mask) for x, value in enumerate(row) if value}
    if not cells:
        return Measurement(reason="empty_mask")
    if any(x in (0, width - 1) or y in (0, height - 1) for x, y in cells):
        return Measurement(reason="clipped_leaf")

    area = len(cells)
    perimeter = 0
    corners = set()
    for x, y in cells:
        neighbors = ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
        perimeter += sum(neighbor not in cells for neighbor in neighbors)
        corners.update(((x, y), (x + 1, y), (x, y + 1), (x + 1, y + 1)))
    return Measurement((area / (height * width), perimeter / sqrt(area),
                        area / _hull_area(corners)))


@dataclass(frozen=True)
class Prediction:
    label: str
    distance: float | None
    reason: str | None = None


@dataclass
class Centroids:
    axes: list[tuple[int, float, float]]
    centers: dict[str, tuple[float, ...]]

    @classmethod
    def fit(cls, training: Iterable[tuple[str, Measurement]], *, shape: bool):
        """Fit on (label, Measurement) pairs supplied by the training split."""
        groups = {label: [] for label in LABELS}
        for label, measurement in training:
            if label not in groups:
                raise ValueError("unexpected training label")
            if measurement.reason is None:
                groups[label].append(measurement.values)
        if not all(groups.values()):
            raise ValueError("each reference class needs usable training masks")
        rows = groups[LABELS[0]] + groups[LABELS[1]]
        axes = []
        for index in range(3 if shape else 1):
            column = [row[index] for row in rows]
            scale = pstdev(column)
            if scale:
                axes.append((index, fmean(column), scale))
        centers = {
            label: tuple((fmean(row[i] for row in group) - mean) / scale
                         for i, mean, scale in axes)
            for label, group in groups.items()
        }
        return cls(axes, centers)

    def predict(self, measurement: Measurement, cutoff: float = inf) -> Prediction:
        if measurement.reason:
            return Prediction("review", None, measurement.reason)
        point = tuple((measurement.values[i] - mean) / scale for i, mean, scale in self.axes)
        ranked = sorted((dist(point, center), label) for label, center in self.centers.items())
        distance, label = ranked[0]
        if distance == ranked[1][0]:
            return Prediction("review", distance, "tied_centroids")
        if distance > cutoff:
            return Prediction("review", distance, "distance_above_threshold")
        return Prediction(label, distance)


def tune_cutoff(model: Centroids, validation: Iterable[tuple[str, Measurement]]) -> float:
    """Maximize correct accepts minus wrong accepts, preferring smaller cutoffs."""
    predictions = [(label, model.predict(measurement)) for label, measurement in validation]
    if {label for label, _ in predictions} != set(LABELS):
        raise ValueError("validation requires both reference classes")
    candidates = {-inf}
    for _, prediction in predictions:
        if prediction.reason is None:
            candidates.add(prediction.distance)

    def utility(cutoff):
        return sum(1 if label == prediction.label else -1
                   for label, prediction in predictions
                   if prediction.reason is None and prediction.distance <= cutoff)

    return max(sorted(candidates), key=utility)
