"""Count evidence for a future plant-level split without assigning or fitting."""

import csv
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256

from .photo_pilot import ADDITIONAL_IDS, ROOT, SAMPLE_IDS, inventory_path
from .silhouettes import LABELS


# The first image-level experiment also consumes these photos as development data.
EXPLORATION_IDS = (
    "img001", "img002", "img004", "img005", "img008", "img009", "img011", "img012",
    "img014", "img017", "img019", "img022", "img023", "img024", "img027", "img028",
    "img031", "img032", "img033", "img035", "img036", "img037",
)


@dataclass
class Support:
    rows: int = 0
    unique: int = 0
    excluded: int = 0
    # Independent field counts among remaining distinct photos.
    verified: int = 0
    identified: int = 0
    lit: int = 0
    # Whole plants with complete records.
    sun_only: int = 0
    with_shade: int = 0


def read_inventory(stream):
    """Check the local files one at a time without decoding or exporting photos."""
    reader = csv.DictReader(stream, strict=True)
    required = {"sample_id", "image_path", "label", "plant_id", "lighting", "sha256"}
    fields = reader.fieldnames or []
    if not required.issubset(fields) or len(fields) != len(set(fields)):
        raise ValueError("missing or repeated inventory columns")
    rows = []
    for row in reader:
        if None in row or None in row.values():
            raise ValueError("wrong number of inventory fields")
        digest = sha256()
        with inventory_path(row, "image_path", "data/raw").open("rb") as source:
            for chunk in iter(lambda: source.read(65536), b""):
                digest.update(chunk)
        if digest.hexdigest() != row["sha256"]:
            raise ValueError("photo hash differs from inventory")
        rows.append(row)
    return rows


def audit(rows, development_ids):
    """Exclude development content and known related plants before counting."""
    counts = {label: Support() for label in (*LABELS, "unfamiliar")}
    seen = set()
    photos = {}
    development = set()
    plant_labels = {}
    for row in rows:
        sample = row["sample_id"].strip()
        if not sample or sample in seen:
            raise ValueError("missing or repeated sample ID")
        seen.add(sample)
        label = row["label"]
        plant = row["plant_id"].strip().casefold()
        light = row["lighting"].strip().casefold()
        verified = row.get("label_verified", "").strip().casefold() == "yes"
        if label not in counts or light not in ("", "unknown", "sun", "shade"):
            raise ValueError("unexpected class or lighting")
        if plant == "unknown":
            plant = ""
        if plant and plant_labels.setdefault(plant, label) != label:
            raise ValueError("inconsistent labels for one plant")
        key = row["sha256"]
        metadata = (label, plant, light, verified)
        if photos.setdefault(key, metadata) != metadata:
            raise ValueError("inconsistent records for identical photo content")
        if sample in development_ids:
            development.add(key)
        counts[label].rows += 1

    if not set(development_ids) <= seen or len(development) != len(development_ids):
        raise ValueError("missing or duplicated development photo")
    excluded_plants = {photos[key][1] for key in development} - {""}
    lights = defaultdict(set)
    for key, (label, plant, light, verified) in photos.items():
        group = counts[label]
        group.unique += 1
        if key in development or plant in excluded_plants:
            group.excluded += 1
            continue
        group.verified += verified
        group.identified += bool(plant)
        group.lit += light in ("sun", "shade")
        if plant:
            lights[plant].add(light if verified else "unknown")

    for plant, conditions in lights.items():
        group = counts[plant_labels[plant]]
        if conditions == {"sun"}:
            group.sun_only += 1
        elif "shade" in conditions and conditions <= {"sun", "shade"}:
            group.with_shade += 1
    return counts


def main():
    with (ROOT / "data/private/photo_inventory.csv").open(encoding="utf-8-sig", newline="") as stream:
        counts = audit(read_inventory(stream), SAMPLE_IDS + ADDITIONAL_IDS + EXPLORATION_IDS)
    for label, group in counts.items():
        print(f"{label}: {group.rows} rows, {group.unique} distinct, {group.excluded} excluded")
        print(f"  Remaining photos: {group.unique - group.excluded}, verified labels: {group.verified}, "
              f"known plant IDs: {group.identified}, known lighting: {group.lit}")
        print(f"  Complete plants: {group.sun_only} sun only, {group.with_shade} with shade")
    if any(counts[label].sun_only < 2 or counts[label].with_shade < 1 for label in LABELS):
        print("Insufficient groups for the planned pilot. Each reference class needs "
              "two sun-only plants and one separate plant with shade.")
    else:
        print("Check provenance, related photos and mask quality before freezing a split.")
    if not (counts["unfamiliar"].sun_only or counts["unfamiliar"].with_shade):
        print("No complete unfamiliar plants for the test-only challenge.")


if __name__ == "__main__":
    try:
        main()
    except OSError:
        raise SystemExit("Cannot read the private inventory or a local photo.") from None
    except (csv.Error, ValueError) as error:
        raise SystemExit(f"Invalid photo inventory: {error}") from None
