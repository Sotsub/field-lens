# FieldLens

FieldLens is an offline computer vision notebook for comparing leaf outlines. Select a leaf, inspect the segmentation mask and closest reference, then record your own judgement. The notebook supports exploration and review. It cannot verify species, identify weeds or recommend treatments.

## Launch the notebook

Use Python 3.10+ with Pillow already available. The full notebook and illustrated demo were tested with Python 3.14.6 and Pillow 12.3.0 on Windows. The standard-library silhouette experiment below can run without Pillow. No remote service, GPU or account is used.

```powershell
py -B -m field_lens.notebook
```

Open [FieldLens on this computer](http://127.0.0.1:8765/). Allow a few seconds for the illustrations and training examples to load. Press Ctrl+C in the launching terminal to stop. If the port is occupied, add `--port 8767` and open the printed address.

1. In **Analyze**, switch the same simulated specimen between Sun and Shade. Compare Photo, Overlay and Mask. Click inside a leaf to pick a seed or focus the picture, use the arrow keys and press Enter. Reset point restores automatic selection.
2. In **Evaluation**, inspect the unfamiliar illustrated leaf that the shape model accepts as cassava. The gallery orders five scored examples by centroid distance. Larger distances indicate weaker similarity. The closest actual training example can differ from the closest group average.
3. Upload a JPEG or PNG up to 6 MiB and 16 megapixels. All real uploads require review. The public demo compares against illustrations. On the original project machine, run `py -B -m field_lens.notebook --photo-references` to compare uploads with local provisional photo references instead. Keep that mode private.
4. Choose **Record review** to enter a label, lighting and overlap flag. Open **Review log** to export the table. Uploaded photos are processed in memory. Saved observations and a private file fingerprint remain in `data/private/reviews.sqlite3`. CSV export omits fingerprints, paths, filenames and images. Store any exported files outside version control.

## What the experiments show

| Experiment | Observed result | Limitation |
| --- | --- | --- |
| [Point selection](docs/experiments.md#point-guided-segmentation) | Mean IoU changed from 0.2989 to 0.4329 on ten development images | One leaf was still missed and two masks touched the frame |
| [Simulated lighting](docs/experiments.md#illustrated-release-benchmark) | Shape matched four familiar views and accepted the one unfamiliar leaf as cassava | Two fictional reference plants and one unfamiliar plant, no field accuracy estimate |

The [roadmap](ROADMAP.md) distinguishes the runnable portfolio demo from pending field validation. The underlying real photos, traces and individual decisions are private.

### Verify a clean release

```powershell
py -B -m unittest -q
py -B -m field_lens.evaluation
py -B verify_release.py
```

The verifier creates `build/FieldLens.zip` from an explicit public file list. It extracts into a fresh project-local folder and runs the starter, tests and synthetic evaluation before replacing the ZIP. The package includes no private data, environment, dependencies or model weights. The notebook tests use only a local loopback socket.

## Private photo studies

Run `py -B -m field_lens.point_trial` to replay the ten fixed point selections and refit both models. Outputs are in `data/private/point_trial.csv`.

On ten development photos, the shape classifier matched six provisional labels with automatic masks and nine with traced masks when trained and scored using the same mask type. Switching only the scoring mask from automatic to traced reduced matches to two. These are exploratory image comparisons. The traces await human review, and plant identities and lighting remain unknown. [Results and limitations](docs/experiments.md#paired-mask-comparison).

## Compare traced and automatic masks

On the project machine, run the following command with system Python and the existing Pillow installation.

```powershell
py -B -m field_lens.mask_comparison
```

Open `data/private/mask_comparison.png` for the paired decisions before distance rejection. Green overlay pixels indicate overlap, orange shows extra foreground and blue shows missed leaf pixels. The matching CSV includes both mask sources, fold assignments, measured features, nearest classes, cutoffs and review decisions. This run uses the ten existing polygon traces from segmentation development. The separate 22-photo experiment below has no paired traces.

## Run the exploratory comparison

On the 22 provisional photos, each model matched 13 labels before distance rejection and nine after it. [Earlier results](docs/experiments.md#exploratory-photo-classification).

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
