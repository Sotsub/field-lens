# FieldLens experiments

## 2026-12-18 — Local setup and starter checks

### Commands attempted and observations

| Command or inspection | Observed result |
| --- | --- |
| `git rev-parse --show-toplevel` | The current `field-lens` folder is the active Git root. |
| `git --version` | `git version 2.55.0.windows.4` |
| `git status --short --branch --untracked-files=all` and `git ls-files` | `main` has no commits. The supplied project files were untracked and the index was empty. |
| `git diff --stat` and `git diff --cached --stat` | Both produced empty output. Git diff omits untracked files, which were checked with status and the file listing. |
| `git check-ignore -v -- STATUS.md data/raw/example.png data/private/manifest.csv models/example.pkl` | Each example matched an ignore rule. The examples were path probes. |
| `py -0p` and `py -3.14 --version` | The launcher listed Python 3.14 and 3.12.15. The default runner was Python 3.14.6. |
| `py -B starter.py` | Exit code 0 and the two lines below. |
| `& '.venv/Scripts/python.exe' -B starter.py` | Python 3.12.15 in the project virtual environment. Exit code 0 and the same two lines. |
| Project interpreter inspection using `importlib.metadata` | NumPy, Pillow, OpenCV, scikit-learn, Flask and Streamlit were absent from this virtual environment. |
| `[Environment]::OSVersion.VersionString` and `[Environment]::ProcessorCount` | `Microsoft Windows NT 10.0.26200.0` and four visible logical processors. Windows 10 compatibility remains a target for testing. |
| `Get-CimInstance -ClassName Win32_ComputerSystem -Property TotalPhysicalMemory` | Access denied. The fallback query used Python `ctypes` to call Windows `GetPhysicallyInstalledSystemMemory` and returned 8 GiB. |

### Observed starter output

```text
PASS  0.5
PASS  None
```

The first pair is `{1, 2, 3}` and `{2, 3, 4}`. Their intersection is `{2, 3}` and their union is `{1, 2, 3, 4}`, so the ratio is `2 / 4 = 0.5`. The second pair comprises two empty sets. That makes the union empty and the function returns `None` to avoid division by zero. These examples exercise set arithmetic and the empty-union branch. They provide no evidence about missing-mask handling, image segmentation, species recognition or runtime at photo scale.

Both starter commands were rerun after drafting the plan and produced the same results. A standard-library check of all six assessment Markdown files passed for local links, code fences and trailing whitespace. The Git status check still reported an empty index and an unborn branch.

## Milestone 1 — Mask IoU

The acceptance cases were a pair of grids sharing two of four foreground positions and a valid grid paired with an absent reference. The expected results were `0.5` and `score=None` with `reason='missing_reference'`, respectively.

| Command or check | Observed result |
| --- | --- |
| `py -B -m unittest discover -s tests -v` before implementing the module | Exit code 1 with `ModuleNotFoundError` for `field_lens`. The test suite depended on the new public API. |
| `py -S -B -m unittest discover -s tests -v` | Python 3.14.6 passed all 16 tests with site-package initialization disabled. |
| `& '.venv/Scripts/python.exe' -S -B -m unittest discover -s tests -v` | Python 3.12.15 passed all 16 tests with site-package initialization disabled. |
| `py -B -m unittest` | Default discovery found and passed all 16 tests. |
| `py -B starter.py` and `Get-FileHash -LiteralPath starter.py -Algorithm SHA256` | The original starter still printed `PASS  0.5` and `PASS  None`. The hash matched its value before the milestone. |
| Independent inline check with `py -S -B -` | All 256 ordered pairs of 2×2 binary masks matched an independent set-intersection and set-union calculation. A 256×256 full mask paired with a half-filled mask scored `0.5`. |

The import error was resolved by adding the package and metric module. Tests then confirmed both acceptance cases, identity, symmetry, disjointness, blank masks, missing candidates and invalid grids. Validation failures report the relevant mask and, for bad cells, a one-based row and column. The 256×256 run verified correctness at the planned photo grid size. Photo decoding time, full pipeline memory use and recognition accuracy remain future measurements.

## Planned measurements

| Milestone | Evidence to record |
| --- | --- |
| Synthetic baseline | Fixture and split counts, area-only and shape-feature results on the same fixtures, review outcomes and one reproducible failure. |
| Local photos | Annotated and unannotated image counts, per-lighting IoU and macro F1, coverage, unfamiliar-plant false accepts, errors and local resource measurements. |
