# FieldLens

FieldLens is an offline computer vision portfolio project. Its goal is to outline a leaf in a phone photo, explain whether its shape resembles a cassava reference and ask for review when the evidence is weak. A different plant remains a different or unfamiliar plant. The notebook gives no treatment instructions.

## Current status

The mask intersection over union (IoU) milestone is complete. FieldLens can compare aligned binary grids and explain when an overlap score is unavailable. The silhouette classifier is the next milestone.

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

Run the 16 standard-library tests from the project directory in PowerShell. The `-S` flag runs Python without site-package initialization.

```powershell
py -S -B -m unittest discover -s tests -v
& '.venv/Scripts/python.exe' -S -B -m unittest discover -s tests -v
```

Use either command with the corresponding interpreter. Both commands passed locally on Python 3.14.6 and 3.12.15, respectively. [Verification details](docs/experiments.md#milestone-1--mask-iou).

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

The first classifier experiments will use fictional silhouettes. Phone-photo accuracy claims require separate testing on held-out plants.
