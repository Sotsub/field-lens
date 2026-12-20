# FieldLens

FieldLens is an offline computer vision portfolio project. Its goal is to outline a leaf in a phone photo, explain whether its shape resembles a cassava reference and ask for review when the evidence is weak. A different plant remains a different or unfamiliar plant. The notebook gives no treatment instructions.

## Current status

FieldLens compares area and shape classifiers on 22 photos using provisional labels. Before distance-based review, both matched 13 labels. With review enabled, each matched nine. Several masks merged nearby leaves. Unknown plant identities and lighting limit this experiment to image-level agreement. [Results and limitations](docs/experiments.md#exploratory-photo-classification).

## Run the exploratory comparison

On the project machine, use system Python with the existing Pillow installation. The photos, local inventory and visual review are private. The [silhouette experiment](#run-the-silhouette-experiment) runs from a clean checkout.

```powershell
py -B -m field_lens.photo_experiment
```

Open `data/private/exploration.png` to compare the source photos, predicted masks and decisions. The same directory contains `exploration_review.csv` with the original visual notes, `exploration_masks/` with predicted masks and `exploration_predictions.csv` with each fold, nearest class, distance, cutoff, decision and review reason. The runner leaves source labels and reference masks unchanged. [How the five groups work](docs/architecture.md#exploratory-image-splits).

## Check the photo collection

With the local inventory and raw files in place, run the read-only audit in PowerShell. It uses only the Python standard library.

```powershell
py -S -B -m field_lens.photo_readiness
```

The audit checks file contents and counts distinct photos, development exclusions and complete plant records per class. The [original audit](docs/experiments.md#photo-classification-readiness) found 25 distinct photos outside segmentation development. The classifier comparison used 22 of them. The remaining three have uncertain labels. [How to record new photos](docs/architecture.md#recording-photos-for-classification).

## Reproduce the private photo pilot

On the project machine, use system Python with the existing Pillow installation. These commands read the ignored local inventory, photos and traced PNGs. Run the first command for the three-method comparison. The other two reproduce the original two-photo and ten-photo baselines.

```powershell
py -B -m field_lens.photo_pilot --growth
py -B -m field_lens.photo_pilot
py -B -m field_lens.photo_pilot --expanded
```

Open `data/private/growth_segmentation.png` to compare each photo, traced leaf and three predictions. Green shows agreement, orange shows extra foreground and blue shows missed leaf pixels. The matching CSV records per-image IoU, pixel precision, recall and border contact. The earlier reports use the stems `pilot_segmentation` and `expanded_segmentation`. The synthetic experiment below works independently of these private inputs.

## Run the silhouette experiment

From the project directory in PowerShell, run the following command with an existing Python 3.10+ interpreter.

```powershell
py -S -B -m field_lens.baseline
```

The runner reads the [frozen manifest](fixtures/silhouettes/manifest.csv) and 12 hand-drawn 16×16 masks. It prints split counts, validation cutoffs, individual predictions, review reasons and test metrics. Shape features correctly classified all four held-out reference drawings and also accepted the unfamiliar drawing as cassava. These fixtures exercise the pipeline. Real-photo performance requires a separate experiment. [Results and failure analysis](docs/experiments.md#milestone-2--synthetic-silhouettes).

## Compare two masks

In Python, represent a mask as a rectangular grid with `1` for leaf pixels and `0` for background. The two masks must describe the same pixel grid. From the project directory, use the module like this.

```python
from field_lens.masks import mask_iou

candidate = ((1, 1, 0), (0, 1, 0))
reference = ((0, 1, 1), (0, 1, 0))

print(mask_iou(candidate, reference))  # MaskIoUResult(score=0.5, reason=None)
print(mask_iou(candidate, None))       # MaskIoUResult(score=None, reason='missing_reference')
```

IoU divides the two shared foreground pixels by the four pixels marked in either mask. Identical masks with foreground score `1.0`, and disjoint masks score `0.0`. An all-zero mask paired with a foreground mask also scores `0.0`. Two all-zero masks return the reason `empty_union`. Malformed or differently sized grids raise `ValueError`.

## Verify the milestone

Run the standard-library test suite from the project directory in PowerShell. The `-S` flag runs Python without site-package initialization.

```powershell
py -S -B -m unittest discover -s tests -v
& '.venv/Scripts/python.exe' -S -B -m unittest discover -s tests -v
```

Use either command with the corresponding interpreter. The suite passed locally on Python 3.14.6 and 3.12.15. [Verification details](docs/experiments.md#milestone-2--synthetic-silhouettes).

## Run the starter

From the project directory in PowerShell, use an existing Python 3.10 or newer installation.

```powershell
py -B starter.py
```

If the project already has a working virtual environment, use its interpreter directly without activating it.

```powershell
& '.venv/Scripts/python.exe' -B starter.py
```

Both commands were verified with Python 3.14.6 and 3.12.15, respectively. No packages are needed. The observed output was

```text
PASS  0.5
PASS  None
```

The first example has two shared foreground positions out of four positions in the union. The second has no foreground pixels in either mask, so IoU is undefined and the starter returns `None`.

## Project plan

- [Roadmap](ROADMAP.md) for milestones and the release checklist.
- [Architecture](docs/architecture.md) for the offline pipeline, data requirements and evaluation design.
- [Decisions](docs/decisions.md) for design choices and their trade-offs.
- [Experiments](docs/experiments.md) for commands, observed results and planned measurements.
- [Project brief](docs/brief.md) for the original scope.

The next step is to collect independent plants with verified labels and documented lighting, then freeze the plant assignments before training.
