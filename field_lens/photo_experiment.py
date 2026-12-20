"""Exploratory image-level comparison against provisional visual labels."""

import csv
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean
from tempfile import NamedTemporaryFile

from .photo_pilot import ADDITIONAL_IDS, ROOT, SAMPLE_IDS, inventory_path, pilot_grid
from .photo_readiness import EXPLORATION_IDS, audit, read_inventory
from .segmentation import segment
from .silhouettes import LABELS, Centroids, Measurement, measure, tune_cutoff


FOLDS = 5
PRIVATE = ROOT / "data/private"


@dataclass(frozen=True)
class Example:
    sample_id: str
    label: str
    fold: int
    measurement: Measurement


def assign_folds(rows, reviews, development_ids):
    """Check the frozen review against original content before any model fitting."""
    if len({r["sample_id"] for r in reviews}) != len(reviews):
        raise ValueError("conflicting review entries for a sample")
    selected = [r for r in reviews if r["disposition"] == "explore"]
    ids = [r["sample_id"] for r in selected]
    # The audit rejects repeated IDs, duplicate content and conflicting plant labels.
    audit(rows, [*development_ids, *ids])
    inventory = {row["sample_id"]: row for row in rows}
    for review in selected:
        row = inventory[review["sample_id"]]
        label = review["provisional_label"]
        if (row["duplicate_of"] or label not in LABELS or row["label"] != label
                or review["sha256"] != row["sha256"]):
            raise ValueError("review does not match an original reference photo")
    return image_folds([inventory[key] for key in ids], [inventory[key] for key in development_ids])


def image_folds(rows, excluded=()):
    """Stratify audited, distinct photos by class in stable content-hash order."""
    plants = set()
    for row in [*rows, *excluded]:
        plant = row["plant_id"].strip().casefold()
        if plant not in ("", "unknown"):
            if plant in plants:
                raise ValueError("known repeated plant in image-level comparison")
            plants.add(plant)

    groups = {label: [] for label in LABELS}
    for row in rows:
        if row["label"] not in groups:
            raise ValueError("expected a reference class")
        groups[row["label"]].append((row["sha256"], row["sample_id"]))
    folds = {}
    for group in groups.values():
        if len(group) < FOLDS:
            raise ValueError("each fold needs both provisional classes")
        for index, (_, sample) in enumerate(sorted(group)):
            folds[sample] = index % FOLDS
    return folds


def compare(examples):
    """Use identical rotations for both models, with a separate validation fold."""
    measurements = {e.sample_id: e.measurement for e in examples}
    return score_masks(examples, {"growth": measurements})["growth"]


def score_masks(examples, sources):
    """Fit once per rotation and model, then score each aligned mask source."""
    ids = {e.sample_id for e in examples}
    if len(ids) != len(examples) or any(set(source) != ids for source in sources.values()):
        raise ValueError("each scoring source needs exactly one measurement per photo")
    records = {name: [] for name in sources}
    for test in range(FOLDS):
        validation = (test + 1) % FOLDS
        train = [(e.label, e.measurement) for e in examples if e.fold not in (test, validation)]
        tune = [(e.label, e.measurement) for e in examples if e.fold == validation]
        for method in ("area", "shape"):
            model = Centroids.fit(train, shape=method == "shape")
            cutoff = tune_cutoff(model, tune)
            for e in examples:
                if e.fold != test:
                    continue
                for name, source in sources.items():
                    raw = model.predict(source[e.sample_id])
                    result = model.predict(source[e.sample_id], cutoff)
                    records[name].append(dict(
                        sample_id=e.sample_id, provisional_label=e.label, fold=test + 1,
                        validation_fold=validation + 1, method=method, nearest=raw.label,
                        distance=result.distance, cutoff=cutoff, prediction=result.label,
                        reason=result.reason or "",
                    ))
    return records


def metrics(pairs):
    """Pool held-out decisions. Reviews reduce recall and coverage."""
    hits = sum(label == guess for label, guess in pairs)
    accepted = sum(guess != "review" for _, guess in pairs)
    scores = []
    for label in LABELS:
        support = sum(actual == label for actual, _ in pairs)
        if not support:
            raise ValueError("macro F1 needs both provisional classes")
        predicted = sum(guess == label for _, guess in pairs)
        scores.append(2 * pairs.count((label, label)) / (support + predicted))
    return hits, accepted, fmean(scores)


def growth_mask(row):
    from PIL import Image

    with Image.open(inventory_path(row, "image_path", "data/raw")) as source:
        size = source.size
        grid = pilot_grid(size)
        photo = source.convert("RGB").resize(grid, Image.Resampling.BILINEAR)
    mask = segment(photo.tobytes(), *grid, include_growth=True)["growth"]
    return size, photo, mask


def extract(row, fold):
    from PIL import Image

    _, photo, mask = growth_mask(row)
    example = Example(row["sample_id"], row["label"], fold, measure(mask))
    binary = Image.frombytes("L", photo.size, bytes(255 * v for line in mask for v in line))
    return example, photo, binary


def save_report(records, panels):
    """Write private diagnostics with anonymous IDs and no source metadata."""
    from PIL import Image, ImageDraw, ImageFont

    results = {(r["sample_id"], r["method"]): r for r in records}
    font = ImageFont.load_default(size=16)
    small = ImageFont.load_default(size=14)
    sheet = Image.new("RGB", (1120, 86 + 162 * ((len(panels) + 1) // 2)), "#eff3f2")
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 14), "FieldLens    /    Exploratory photo comparison",
              font=ImageFont.load_default(size=24), fill="#113e36")
    draw.text((20, 51), "Photo and predicted mask    |    Provisional labels only    |    "
              "Green = agreement     Red = disagreement     Amber = review", font=font, fill="#344d49")
    mask_dir = PRIVATE / "exploration_masks"
    mask_dir.mkdir(exist_ok=True)
    for index, (sample, (photo, mask)) in enumerate(panels.items()):
        mask.save(mask_dir / f"{sample}.png")
        x, y = 12 + 554 * (index % 2), 82 + 162 * (index // 2)
        draw.rounded_rectangle((x, y, x + 542, y + 150), radius=9, fill="white")
        for column, panel in enumerate((photo, mask)):
            scale = 134 / max(panel.size)
            size = tuple(max(1, round(v * scale)) for v in panel.size)
            display = panel.resize(size, Image.Resampling.NEAREST if column else Image.Resampling.BILINEAR)
            sheet.paste(display, (x + 75 + 140 * column - size[0] // 2, y + 75 - size[1] // 2))
        ref = results[sample, "area"]
        label = ref["provisional_label"]
        draw.text((x + 300, y + 18), f"{sample}    /    Fold {ref['fold']}",
                  font=small, fill="#546a65")
        draw.text((x + 300, y + 42), f"Label    {label}", font=font, fill="#142c26")
        for line, method in enumerate(("area", "shape")):
            prediction = results[sample, method]["prediction"]
            color = "#087754" if prediction == label else "#b33137"
            draw.text((x + 300, y + 78 + line * 25), f"{method.title()}    {prediction}",
                      font=font, fill="#955900" if prediction == "review" else color)
    sheet.save(PRIVATE / "exploration.png")
    write_records(PRIVATE / "exploration_predictions.csv", records)


def write_records(path, records):
    stream = NamedTemporaryFile(dir=PRIVATE, mode="w", newline="", encoding="utf-8", delete=False)
    report = Path(stream.name)
    try:
        with stream:
            writer = csv.DictWriter(stream, list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        report.replace(path)
    finally:
        report.unlink(missing_ok=True)


def run():
    with (PRIVATE / "photo_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = read_inventory(stream)
    with (PRIVATE / "exploration_review.csv").open(encoding="utf-8-sig", newline="") as stream:
        reviews = list(csv.DictReader(stream, strict=True))
    folds = assign_folds(rows, reviews, SAMPLE_IDS + ADDITIONAL_IDS)
    if set(folds) != set(EXPLORATION_IDS):
        raise ValueError("unexpected selection for the frozen experiment")
    examples, panels = [], {}
    for row in sorted(rows, key=lambda r: r["sample_id"]):
        sample = row["sample_id"]
        if sample in folds:
            example, photo, mask = extract(row, folds[sample])
            examples.append(example)
            panels[sample] = photo, mask
    records = compare(examples)
    save_report(records, panels)
    print("Exploratory only. Units are images with provisional labels, plant IDs unknown.")
    for method in ("area", "shape"):
        for output in ("nearest", "prediction"):
            pairs = [(r["provisional_label"], r[output]) for r in records if r["method"] == method]
            hits, accepted, score = metrics(pairs)
            print(f"{method} {output}: matches={hits}/{len(pairs)} "
                  f"coverage={accepted}/{len(pairs)} macro F1={score:.4f}")


if __name__ == "__main__":
    try:
        run()
    except ImportError:
        raise SystemExit("Use the local interpreter with Pillow available.") from None
    except OSError:
        raise SystemExit("Cannot read the private inputs or write the report.") from None
    except (csv.Error, KeyError, ValueError) as error:
        raise SystemExit(f"Invalid experiment input: {error}") from None
