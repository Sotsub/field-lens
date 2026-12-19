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

## Milestone 2 — Synthetic silhouettes

All labels and lighting tags describe hand-drawn fixtures. There are 12 masks of 16×16 cells from ten fictional plants. Shade designates a held-out capture group. The drawings simulate outline changes and do not simulate camera optics or measure robustness to actual lighting.

| Frozen split | Samples / plants | Synthetic support |
| --- | --- | --- |
| Train | 4 / 4 | Sun, two plants per reference class |
| Validation | 3 / 3 | Sun, one cassava and two other-reference plants |
| Test | 5 / 3 | One cassava and one other-reference plant each drawn in sun and shade, plus one unfamiliar plant in shade |

### Observed comparison

| Rule | Validation cutoff | Validation correct / wrong / review | Known test correct / accepted / total | Known macro F1, sun / shade | Unfamiliar accepted as cassava |
| --- | ---: | --- | --- | --- | --- |
| Area only | 0.078811 | 1 / 0 / 2 | 2 / 4 / 4 | 0.333 / 0.333 | 0 / 1 |
| Area, perimeter and solidity | 1.077119 | 3 / 0 / 0 | 4 / 4 / 4 | 1.000 / 1.000 | 1 / 1 |

Distances are in each model’s standardized feature space. Cutoffs in the table are rounded for display. Macro F1 averages the two class F1 scores equally. For each class, F1 is twice its correct accepts divided by its true sample count plus the number predicted in that class. A reviewed reference drawing remains in the true count. Coverage counts all accepted reference samples. The unfamiliar drawing is reported separately.

| True group | Area predictions (cassava / other / review) | Shape predictions (cassava / other / review) |
| --- | --- | --- |
| Cassava | 0 / 2 / 0 | 2 / 0 / 0 |
| Other reference | 0 / 2 / 0 | 0 / 2 / 0 |
| Unfamiliar challenge | 0 / 1 / 0 | 1 / 0 / 0 |

The area rule assigned both views of cassava plant `c4` to the other-reference group. Shape recovered those views but also accepted unfamiliar drawing `s12` as cassava at distance 0.808214. The held-out cassava drawing `s08` received the same distance to the displayed precision. With only two held-out reference plants, the perfect shape score gives little information about generalisation.

### Commands and verification

- `py -S -B -m unittest -q` passed the original 16 tests before development. The first focused silhouette test failed to import the new module before implementation.
- A Windows temporary-directory permission error interrupted the first full test run. The manifest tests now use a temporary CSV in the project folder and clean it up. The empty directory from the failed run was removed.
- `py -S -B -m unittest -q` and `& '.venv/Scripts/python.exe' -S -B -m unittest -q` each passed all 28 tests. They cover IoU regression, grid geometry, unusable masks, train-only scaling, ties, threshold boundaries, split leakage, manifest failures and the end-to-end comparison.
- `py -S -B -m field_lens.baseline` and the same command using the project virtual environment printed identical results on Python 3.14.6 and 3.12.15. `py -B starter.py` printed both original PASS lines.
- A single CPU run of `run()` under Python 3.14.6 took 0.059 seconds with allocation tracing enabled. Peak traced Python allocations were 444,954 bytes. The measurement includes fixture loading and captured output, starts after imports, and excludes interpreter startup and untraced process memory.

## Planned measurements

| Milestone | Evidence to record |
| --- | --- |
| Local photos | Annotated and unannotated image counts, per-lighting IoU and macro F1, coverage, unfamiliar-plant false accepts, errors and local resource measurements. |
