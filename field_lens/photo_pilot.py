"""Evaluate the original or expanded photo set using local Pillow."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile

from .masks import mask_iou
from .segmentation import segment


ROOT = Path(__file__).resolve().parents[1]
SAMPLE_IDS = ("img015", "img034")
ADDITIONAL_IDS = ("img003", "img010", "img018", "img020", "img025", "img026", "img030", "img038")


def select_samples(rows, expanded=False):
    """Keep the comparison independent of inventory order or future annotations."""
    ids = SAMPLE_IDS + ADDITIONAL_IDS if expanded else SAMPLE_IDS
    selected = [row for row in rows if row["sample_id"] in ids]
    selected.sort(key=lambda row: row["sample_id"])
    if [row["sample_id"] for row in selected] != sorted(ids):
        raise ValueError("each selected ID must occur exactly once")
    if any(row["duplicate_of"] or not row["mask_path"] for row in selected):
        raise ValueError("selected rows must have a trace and be original inventory entries")
    if len({row["sha256"] for row in selected}) != len(ids):
        raise ValueError("duplicate photo content in evaluation set")
    return selected


def pilot_grid(size):
    width, height = size
    scale = min(1.0, 256 / max(size))
    return max(1, round(width * scale)), max(1, round(height * scale))


def reference_grid(image, original_size, target_size):
    from PIL import Image

    if image.size != original_size:
        raise ValueError("reference and photo dimensions differ")
    rgba = image.convert("RGBA")
    colours = rgba.getcolors(2)
    allowed = {(0, 0, 0, 255), (255, 255, 255, 255)}
    if colours is None or any(pixel not in allowed for _, pixel in colours):
        raise ValueError("reference pixels must be opaque black or white")
    resized = rgba.convert("L").resize(target_size, Image.Resampling.NEAREST)
    width, height = target_size
    bits = [v // 255 for v in resized.tobytes()]
    return [bits[y * width:(y + 1) * width] for y in range(height)]


def inventory_path(row, field, folder):
    base = (ROOT / folder).resolve()
    relative = Path(row[field])
    path = (ROOT / relative).resolve()
    if not row[field] or relative.anchor or not path.is_relative_to(base):
        raise ValueError(f"{row['sample_id']}: invalid {field}")
    return path


def error_overlay(photo, predicted, reference):
    from PIL import Image

    colours = {(1, 1): (0, 220, 130), (1, 0): (255, 85, 30), (0, 1): (50, 150, 255)}
    pixels = bytearray(photo.tobytes())
    for y, row in enumerate(predicted):
        for x, value in enumerate(row):
            tint = colours.get((value, reference[y][x]))
            if tint:
                i = 3 * (y * photo.width + x)
                for channel, colour in enumerate(tint):
                    pixels[i + channel] = (pixels[i + channel] + 2 * colour) // 3
    return Image.frombytes("RGB", photo.size, bytes(pixels))


def pixel_metrics(mask, reference):
    """Measure agreement with a nonblank reference on one grid."""
    score = mask_iou(mask, reference).score
    actual = sum(map(sum, reference))
    if not actual:
        raise ValueError("expected a traced leaf in the reference")
    predicted = sum(map(sum, mask))
    shared = sum(
        pixel and truth
        for row, labels in zip(mask, reference)
        for pixel, truth in zip(row, labels)
    )
    return {
        "reference_pixels": actual,
        "predicted_pixels": predicted,
        "intersection_pixels": shared,
        "iou": score,
        "precision": shared / predicted if predicted else None,
        "recall": shared / actual,
    }


def print_comparison(records):
    """Give each photo equal weight and report the denominator for precision."""
    for method in dict.fromkeys(row["method"] for row in records):
        rows = [row for row in records if row["method"] == method]
        precisions = [row["precision"] for row in rows if row["precision"] is not None]
        precision = f"{fmean(precisions):.4f}" if precisions else "undefined"
        borders = sum(row["prediction_flag"] == "border_contact" for row in rows)
        extra = sum(row["predicted_pixels"] - row["intersection_pixels"] for row in rows)
        missed = sum(row["reference_pixels"] - row["intersection_pixels"] for row in rows)
        print(
            f"{method} mean IoU={fmean(row['iou'] for row in rows):.4f} "
            f"precision={precision} ({len(precisions)}/{len(rows)} defined) "
            f"recall={fmean(row['recall'] for row in rows):.4f} "
            f"border={borders}/{len(rows)} extra_pixels={extra} missed_pixels={missed}"
        )


def run(expanded=False, *, growth=False):
    from PIL import Image, ImageDraw, ImageFont

    private = ROOT / "data/private"
    with (private / "photo_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        selected = select_samples(csv.DictReader(stream), expanded or growth)

    titles = ["Source", "Traced leaf", "Colour threshold", "Grayscale threshold"]
    if growth:
        titles.append("Region growth")
    sheet = Image.new("RGB", (260 * len(titles), 90 + 290 * len(selected)), "#f4f6f5")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default(size=16)
    draw.text((12, 10), "FieldLens   /   Leaf segmentation", font=font, fill="#14302a")
    for index, (colour, caption) in enumerate((
        ("#00ad72", "Overlap"), ("#ff551e", "Extra foreground"), ("#3296ff", "Missed leaf")
    )):
        x = 465 + 185 * index
        draw.rectangle((x, 14, x + 12, 26), fill=colour)
        draw.text((x + 20, 10), caption, font=font, fill="#14302a")
    for column, title in enumerate(titles):
        draw.text((12 + 260 * column, 48), title, font=font, fill="#14302a")
    records = []
    for number, row in enumerate(selected):
        sample = row["sample_id"]
        source_path = inventory_path(row, "image_path", "data/raw")
        if sha256(source_path.read_bytes()).hexdigest() != row["sha256"]:
            raise ValueError(f"{sample}: photo differs from inventory")
        with Image.open(source_path) as source:
            size = source.size
            grid = pilot_grid(size)
            photo = source.convert("RGB").resize(grid, Image.Resampling.BILINEAR)
        masks = segment(photo.tobytes(), *grid, include_growth=growth)
        with Image.open(inventory_path(row, "mask_path", "data/private")) as trace:
            reference = reference_grid(trace, size, grid)
        reference_count = sum(map(sum, reference))
        top = 80 + number * 290
        draw.line((10, top - 5, sheet.width - 10, top - 5), fill="#bcd0c9")
        traced = error_overlay(photo, reference, reference)
        panels = [(photo, sample), (traced, f"{reference_count} reference pixels")]
        for method, mask in masks.items():
            metrics = pixel_metrics(mask, reference)
            score = metrics["iou"]
            touches_edge = any(mask[0]) or any(mask[-1]) or any(r[0] or r[-1] for r in mask)
            count = metrics["predicted_pixels"]
            flag = "clear_border"
            if not count:
                flag = "empty_mask"
            elif touches_edge:
                flag = "border_contact"
            print(sample, row["lighting"], method, f"{grid[0]}x{grid[1]}",
                  f"predicted={count}", f"reference={reference_count}",
                  f"IoU={score:.4f}", flag)
            records.append({
                "sample_id": sample, "group": row["label"], "lighting": row["lighting"],
                "background": row.get("background", ""), "overlap": row.get("overlap", ""),
                "clipped": row.get("clipped", ""), "method": method,
                **metrics, "prediction_flag": flag,
            })
            panels.append((error_overlay(photo, mask, reference), f"IoU {score:.4f}    {flag}"))
        for column, (panel, caption) in enumerate(panels):
            factor = min(246 / panel.width, 245 / panel.height)
            display = (max(1, round(panel.width * factor)), max(1, round(panel.height * factor)))
            left = 260 * column
            draw.text((left + 12, top + 3), caption, font=font, fill="#14302a")
            position = (left + (260 - display[0]) // 2, top + 29 + (245 - display[1]) // 2)
            sheet.paste(panel.resize(display, Image.Resampling.NEAREST), position)
    print_comparison(records)
    stem = "expanded_segmentation" if expanded else "pilot_segmentation"
    if growth:
        stem = "growth_segmentation"
    save_report(private, stem, sheet, records)


def save_report(private, stem, sheet, records):
    """Finish rendering both outputs before replacing previous reports."""
    with NamedTemporaryFile(dir=private, suffix=".png", delete=False) as output:
        gallery = Path(output.name)
    report = None
    try:
        sheet.save(gallery)
        with NamedTemporaryFile(dir=private, mode="w", newline="", encoding="utf-8",
                                delete=False) as output:
            report = Path(output.name)
            writer = csv.DictWriter(output, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        report.replace(private / f"{stem}.csv")
        gallery.replace(private / f"{stem}.png")
    finally:
        gallery.unlink(missing_ok=True)
        if report is not None:
            report.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expanded", action="store_true", help="score all ten traced photos")
    parser.add_argument("--growth", action="store_true", help="compare region growth on all ten photos")
    args = parser.parse_args()
    try:
        run(args.expanded, growth=args.growth)
    except ImportError as error:
        raise SystemExit("Use a local interpreter with Pillow available for photo decoding.") from error
    except (ValueError, OSError, KeyError) as error:
        raise SystemExit(f"Photo pilot input error: {error}") from error
