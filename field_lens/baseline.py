"""Run the frozen synthetic silhouette comparison with python -m field_lens.baseline."""

import argparse
import csv
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from statistics import fmean

from .silhouettes import LABELS, Centroids, Measurement, measure, tune_cutoff


MANIFEST = Path(__file__).resolve().parents[1] / "fixtures/silhouettes/manifest.csv"
FIELDS = "sample_id plant_id capture_session_id label lighting setting image_path mask_path split".split()


@dataclass(frozen=True)
class Sample:
    sample_id: str
    plant_id: str
    split: str
    label: str
    lighting: str
    measurement: Measurement


def read_mask(root, relative):
    if not relative:
        return None
    name = Path(relative)
    path = (root / name).resolve()
    if name.anchor or not path.is_relative_to(root):
        raise ValueError("mask path must be relative and within the fixture directory")
    lines = path.read_text(encoding="ascii").splitlines()
    if any(set(line) - {"0", "1"} for line in lines):
        raise ValueError("mask text requires binary digits")
    return [list(map(int, line)) for line in lines]


def load_manifest(path=MANIFEST):
    samples = {}
    plants = {}
    root = path.resolve().parent
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if sorted(reader.fieldnames or []) != sorted(FIELDS):
            raise ValueError("unexpected manifest columns")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"wrong field count at line {reader.line_num}")
            required = ("sample_id", "plant_id", "capture_session_id", "setting")
            if any(not row[key].strip() for key in required):
                raise ValueError(f"missing manifest identifier at line {reader.line_num}")
            sample_id, plant = row["sample_id"], row["plant_id"]
            split, label, light = row["split"], row["label"], row["lighting"]
            if sample_id in samples:
                raise ValueError("duplicate sample ID")
            if split not in ("train", "validation", "test") or light not in ("sun", "shade"):
                raise ValueError("invalid split or lighting")
            if label not in (*LABELS, "unfamiliar"):
                raise ValueError("invalid label")
            if (light == "shade" or label == "unfamiliar") and split != "test":
                raise ValueError("shade and unfamiliar examples belong in test")
            if plants.setdefault(plant, (split, label)) != (split, label):
                raise ValueError("plant crosses splits or labels")
            try:
                values = measure(read_mask(root, row["mask_path"]))
            except OSError as exc:
                raise ValueError(f"sample {sample_id} has an unreadable mask") from exc
            except ValueError as exc:
                raise ValueError(f"sample {sample_id} has an invalid mask: {exc}") from exc
            samples[sample_id] = Sample(sample_id, plant, split, label, light, values)
    for split in ("train", "validation", "test"):
        labels = {sample.label for sample in samples.values() if sample.split == split}
        if not set(LABELS) <= labels:
            raise ValueError(f"{split} requires both reference classes")
    if not any(s.lighting == "shade" for s in samples.values()):
        raise ValueError("the held-out shade condition needs test samples")
    return [samples[key] for key in sorted(samples)]


def summarize(rows):
    """Print known-class F1 and coverage, and keep challenge inputs separate."""
    known = [(s, p) for s, p in rows if s.label in LABELS]
    for lighting in ("all", "sun", "shade"):
        group = [(s.label, p.label) for s, p in known if lighting == "all" or s.lighting == lighting]
        if not group:
            continue
        scores = []
        for label in LABELS:
            support = sum(truth == label for truth, _ in group)
            if support:
                hits = group.count((label, label))
                predicted = sum(guess == label for _, guess in group)
                scores.append(2 * hits / (support + predicted))
        macro = f"{fmean(scores):.3f}" if len(scores) == len(LABELS) else "n/a"
        accepted = sum(guess != "review" for _, guess in group)
        print(f"  {lighting}: macro F1={macro}, coverage={accepted}/{len(group)}")
    challenge = [p for s, p in rows if s.label == "unfamiliar"]
    print(f"  unfamiliar accepted as cassava={sum(p.label == 'cassava' for p in challenge)}/{len(challenge)}")


def run(path=MANIFEST):
    samples = load_manifest(path)
    for name in ("train", "validation", "test"):
        group = [s for s in samples if s.split == name]
        counts = Counter((s.label, s.lighting) for s in group)
        print(f"{name}: {len(group)} samples, {len({s.plant_id for s in group})} plants; {dict(counts)}")
    training = [(s.label, s.measurement) for s in samples if s.split == "train"]
    validation = [(s.label, s.measurement) for s in samples if s.split == "validation"]
    for shape in (False, True):
        model = Centroids.fit(training, shape=shape)
        cutoff = tune_cutoff(model, validation)
        print(f"{'shape' if shape else 'area'} cutoff={cutoff:.6f}")
        rows = []
        for s in samples:
            if s.split == "train":
                continue
            prediction = model.predict(s.measurement, cutoff)
            distance = "-" if prediction.distance is None else f"{prediction.distance:.6f}"
            print(s.split, s.sample_id, s.label, prediction.label, distance, prediction.reason or "-")
            if s.split == "test":
                rows.append((s, prediction))
        summarize(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    args = parser.parse_args()
    try:
        run(args.manifest)
    except (ValueError, OSError) as error:
        parser.exit(2, f"Baseline input error: {error}\n")
