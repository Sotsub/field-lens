"""Compare traced and automatically segmented leaves on paired development photos."""

import csv
from collections import Counter
from dataclasses import dataclass
from statistics import fmean

from .photo_experiment import (
    FOLDS, PRIVATE, Example, growth_mask, image_folds, metrics, score_masks, write_records,
)
from .photo_pilot import (
    error_overlay, inventory_path, pixel_metrics, reference_grid, select_samples,
)
from .photo_readiness import audit, read_inventory
from .silhouettes import LABELS, Measurement, measure


@dataclass(frozen=True)
class MaskPair:
    sample_id: str
    label: str
    fold: int
    growth: Measurement
    trace: Measurement
    iou: float


def measure_pair(sample, label, fold, growth, trace):
    """Require a usable reference but retain failures of the automatic method."""
    iou = pixel_metrics(growth, trace)["iou"]
    reference = measure(trace)
    if reference.reason:
        raise ValueError(f"unusable reference: {reference.reason}")
    return MaskPair(sample, label, fold, measure(growth), reference, iou)


def compare_pairs(pairs):
    """Cross both training sources with both scoring sources on the same folds."""
    expected = Counter((fold, label) for fold in range(FOLDS) for label in LABELS)
    if Counter((p.fold, p.label) for p in pairs) != expected:
        raise ValueError("each fold requires exactly one photo per class")
    sources = {
        "growth": {p.sample_id: p.growth for p in pairs},
        "trace": {p.sample_id: p.trace for p in pairs},
    }
    overlaps = {p.sample_id: p.iou for p in pairs}
    records = []
    for fit, masks in sources.items():
        examples = [Example(p.sample_id, p.label, p.fold, masks[p.sample_id]) for p in pairs]
        for score, decisions in score_masks(examples, sources).items():
            for row in decisions:
                sample = row["sample_id"]
                measurement = sources[score][sample]
                area, perimeter, solidity = measurement.values or (None, None, None)
                records.append(dict(**row, fit_mask=fit, score_mask=score, iou=overlaps[sample],
                                    area_fraction=area, normalized_perimeter=perimeter,
                                    solidity=solidity))
    return records


def summarize(records):
    print("Provisional labels on development photos. Fit includes validation.")
    for fit in ("growth", "trace"):
        for score in ("growth", "trace"):
            for method in ("area", "shape"):
                rows = [r for r in records if (r["fit_mask"], r["score_mask"], r["method"])
                        == (fit, score, method)]
                print(f"{fit} -> {score} {method}")
                for key in ("nearest", "prediction"):
                    hits, accepted, f1 = metrics([(r["provisional_label"], r[key]) for r in rows])
                    print(f"  {key}: matches={hits}/{len(rows)} reviews={len(rows) - accepted} "
                          f"macro F1={f1:.4f}")


def save_gallery(pairs, panels, records):
    """Show paired end-to-end decisions before distance rejection."""
    from PIL import Image, ImageDraw, ImageFont

    decisions = {(r["sample_id"], r["method"], r["score_mask"]): r["nearest"]
                 for r in records if r["fit_mask"] == r["score_mask"]}
    sheet = Image.new("RGB", (1020, 136 + 140 * len(pairs)), "#e7efec")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    small = ImageFont.load_default(size=14)
    draw.text((18, 12), "FieldLens    /    What changes with a traced outline?",
              font=ImageFont.load_default(size=25), fill="#113d32")
    draw.text((18, 50), "Green = overlap    Orange = growth only    Blue = trace only"
              "       |       Nearest class before review, fitted with the indicated mask",
              font=small, fill="#354c49")
    for x, title in ((18, "Photo"), (158, "Overlap"), (310, "Provisional label"),
                     (550, "Area"), (770, "Area + shape")):
        draw.text((x, 95), title, font=font, fill="#113d32")
    for index, (pair, images) in enumerate(zip(pairs, panels, strict=True)):
        y = 125 + index * 140
        draw.rounded_rectangle((10, y, 1010, y + 134), radius=8, fill="white")
        for x, image in zip((82, 222), images):
            size = tuple(max(1, round(124 * side / max(image.size))) for side in image.size)
            sheet.paste(image.resize(size, Image.Resampling.NEAREST),
                        (x - size[0] // 2, y + 67 - size[1] // 2))
        draw.text((310, y + 22), f"{pair.sample_id}    /    Fold {pair.fold + 1}",
                  font=small, fill="#536462")
        draw.text((310, y + 53), pair.label, font=font, fill="#193c34")
        draw.text((310, y + 85), f"IoU  {pair.iou:.3f}", font=font, fill="#536462")
        for dy, source in ((35, "growth"), (77, "trace")):
            draw.text((475, y + dy), source.title(), font=small, fill="#536462")
            for x, method in ((550, "area"), (770, "shape")):
                guess = decisions[pair.sample_id, method, source]
                colour = "#087754" if guess == pair.label else "#b33137"
                draw.text((x, y + dy), guess, font=font, fill=colour)
    sheet.save(PRIVATE / "mask_comparison.png")


def run():
    from PIL import Image

    with (PRIVATE / "photo_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = read_inventory(stream)
    selected = select_samples(rows, expanded=True)
    audit(rows, [r["sample_id"] for r in selected])
    folds = image_folds(selected)
    pairs, panels = [], []
    for row in selected:
        sample = row["sample_id"]
        size, photo, growth = growth_mask(row)
        with Image.open(inventory_path(row, "mask_path", "data/private")) as reference:
            trace = reference_grid(reference, size, photo.size)
        pairs.append(measure_pair(sample, row["label"], folds[sample], growth, trace))
        panels.append((photo, error_overlay(photo, growth, trace)))
    records = compare_pairs(pairs)
    save_gallery(pairs, panels, records)
    write_records(PRIVATE / "mask_comparison.csv", records)
    print(f"{len(pairs)} paired photos, mean IoU={fmean(p.iou for p in pairs):.4f}")
    summarize(records)


if __name__ == "__main__":
    try:
        run()
    except ImportError:
        raise SystemExit("Use the local interpreter with Pillow available.") from None
    except OSError:
        raise SystemExit("Cannot read a private photo or trace, or write the report.") from None
    except (csv.Error, KeyError, ValueError) as error:
        raise SystemExit(f"Invalid mask comparison input: {error}") from None
