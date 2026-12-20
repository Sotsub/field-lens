"""Replay one assistant-selected point per development image on the pilot grid."""

import csv
from statistics import fmean

from .photo_experiment import PRIVATE, Example, compare, growth_mask, image_folds, metrics, write_records
from .photo_pilot import inventory_path, pixel_metrics, reference_grid, select_samples
from .photo_readiness import audit, read_inventory
from .segmentation import segment
from .silhouettes import measure


# Chosen from photos and existing target descriptions before running point growth.
POINTS = {
    "img003": (64, 84), "img010": (80, 70), "img015": (52, 72), "img018": (30, 62),
    "img020": (47, 48), "img025": (49, 56), "img026": (61, 109), "img030": (76, 71),
    "img034": (80, 48), "img038": (39, 66),
}


def run():
    from PIL import Image

    with (PRIVATE / "photo_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = read_inventory(stream)
    audit(rows, POINTS)
    selected = select_samples(rows, expanded=True)
    folds = image_folds(selected)
    if set(folds) != set(POINTS):
        raise ValueError("points must match the paired development photos")
    examples = {"centre": [], "point": []}
    scores = {}
    for row in selected:
        sample = row["sample_id"]
        size, photo, centre = growth_mask(row)
        point = segment(photo.tobytes(), *photo.size, include_growth=True, point=POINTS[sample])["growth"]
        with Image.open(inventory_path(row, "mask_path", "data/private")) as reference:
            trace = reference_grid(reference, size, photo.size)
        for mode, mask in (("centre", centre), ("point", point)):
            scores[sample, mode] = pixel_metrics(mask, trace)
            examples[mode].append(Example(sample, row["label"], folds[sample], measure(mask)))
        print(sample, *(f"{scores[sample, m]['iou']:.4f}" for m in examples))

    records = []
    for mode, group in examples.items():
        values = [scores[e.sample_id, mode] for e in group]
        print(mode, f"mean IoU={fmean(v['iou'] for v in values):.4f}",
              "zero overlap", sum(v["iou"] == 0 for v in values),
              "extra pixels", sum(v["predicted_pixels"] - v["intersection_pixels"] for v in values))
        decisions = compare(group)
        for row in decisions:
            sample = row["sample_id"]
            x, y = POINTS[sample] if mode == "point" else ("", "")
            records.append(dict(**row, mode=mode, x=x, y=y, **scores[sample, mode]))
        for method in ("area", "shape"):
            for field in ("nearest", "prediction"):
                result = metrics([(r["provisional_label"], r[field]) for r in decisions
                                  if r["method"] == method])
                print(method, field, "matches, accepted, macro F1", result)
    write_records(PRIVATE / "point_trial.csv", records)


if __name__ == "__main__":
    try:
        run()
    except (OSError, ImportError, csv.Error, KeyError, ValueError):
        raise SystemExit("Check the private inventory, paired traces and local Pillow installation.") from None
