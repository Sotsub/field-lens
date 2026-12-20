"""Score the offline illustrated demo using the frozen synthetic plant split."""

from dataclasses import dataclass
from math import dist
from statistics import fmean
from time import perf_counter

from .baseline import load_manifest
from .masks import mask_iou
from .photo_experiment import metrics
from .photo_pilot import pilot_grid
from .segmentation import segment
from .silhouettes import LABELS, Centroids, measure, tune_cutoff
from .specimens import render


def outline(photo, point=None):
    from PIL import Image

    grid = pilot_grid(photo.size)
    small = photo.resize(grid, Image.Resampling.BILINEAR)
    return segment(small.tobytes(), *grid, include_growth=True, point=point)["growth"]


@dataclass
class ReferenceModel:
    model: Centroids
    cutoff: float
    references: dict

    def closest(self, measured):
        if measured.reason:
            return None

        def distance(key):
            ref = self.references[key][1]
            return dist([ref.values[i] / scale for i, _, scale in self.model.axes],
                        [measured.values[i] / scale for i, _, scale in self.model.axes])

        return min(self.references, key=lambda k: (distance(k), k))


def fit(training, validation, shape):
    model = Centroids.fit(training.values(), shape=shape)
    return ReferenceModel(model, tune_cutoff(model, validation), training)


def summarize(cases):
    rows = []
    for light in ("sun", "shade"):
        group = [c for c in cases if c["lighting"] == light]
        known = [c for c in group if c["label"] in LABELS]
        unknown = [c for c in group if c["label"] == "unfamiliar"]
        for method in ("area", "shape"):
            hits, accepted, score = metrics([(c["label"], c[method]) for c in known])
            rows.append(dict(lighting=light, method=method, images=len(known),
                             plants=len({c["plant"] for c in known}), hits=hits,
                             reviews=len(known) - accepted, macro_f1=score,
                             iou=fmean(c["iou"] for c in known), unfamiliar=len(unknown),
                             false_accepts=sum(c[method] == "cassava" for c in unknown)))
    return rows


def evaluate():
    training, validation, test = {}, [], []
    for sample in load_manifest():
        photo, truth = render(sample.plant_id, sample.lighting)
        mask = outline(photo)
        value = measure(mask)
        if sample.split == "train":
            training[sample.sample_id] = sample.label, value
        elif sample.split == "validation":
            validation.append((sample.label, value))
        else:
            test.append((sample, value, mask_iou(mask, truth).score))
    models = {key: fit(training, validation, key == "shape") for key in ("area", "shape")}
    cases = []
    for sample, value, overlap in test:
        case = dict(id=sample.sample_id, plant=sample.plant_id, label=sample.label,
                    lighting=sample.lighting, iou=overlap)
        for key, bundle in models.items():
            pred = bundle.model.predict(value, bundle.cutoff)
            case[key] = pred.label
            if key == "shape":
                case["distance"] = pred.distance
                case["reason"] = pred.reason
        cases.append(case)
    cases.sort(key=lambda c: (c["distance"] is not None, -(c["distance"] or 0), c["id"]))
    return models["shape"], cases, summarize(cases)


if __name__ == "__main__":
    import tracemalloc

    start = perf_counter()
    model, cases, rows = evaluate()
    print(f"Illustrated demo, single run {perf_counter() - start:.3f}s, shape cutoff {model.cutoff:.3f}")
    for row in rows:
        print(row)
    for case in cases:
        print(case)
    tracemalloc.start()
    evaluate()
    print(f"Peak traced allocations during repeat {tracemalloc.get_traced_memory()[1]/2**20:.2f} MiB")
