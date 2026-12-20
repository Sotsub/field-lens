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

See the completed pilot below for the first two annotated photos.

| Milestone | Evidence to record |
| --- | --- |
| Local photos | Annotated and unannotated image counts, per-lighting IoU and macro F1, coverage, unfamiliar-plant false accepts, errors and local resource measurements. |

## Two-photo segmentation pilot

At the start of the pilot, two of 35 distinct downloaded photos had one visible leaf traced each. Both pilot lighting labels and plant IDs are unknown. Reference paths, originals and overlays are private. These are exploratory measurements on two selected thumbnails with approximate manual outlines.

| Photo | Evaluation grid | Traced pixels | Colour pixels | Colour IoU | Grayscale pixels | Grayscale IoU |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| img015, cassava folder | 120×160 | 1,391 | 15,859 | 0.0873 | 4,249 | 0.3059 |
| img034, other-reference folder | 120×90 | 2,066 | 5,684 | 0.3635 | 4,787 | 0.2444 |

Mean per-image IoU in the unknown-lighting group was **0.2254** for colour and **0.2751** for grayscale, with two scored pairs per method. All four predictions touched the frame edge. Both traced leaves clear the frame. On img015 the colour component merged the pale cassava leaf with surrounding green foliage. Grayscale isolated more of its outline but still included neighbouring leaves. On img034 the colour mask covered most of the target plus the second leaf and parts of the background. Grayscale missed the lighter upper portion of the target and selected shaded background. The private overlay shows agreement in green, extra foreground in orange and missed foreground in blue.

### Observed checks

- Before implementation, `py -S -B -m unittest -q` passed all 28 existing tests. The first neutral-image test initially failed because the segmentation module did not yet exist.
- `py -B -m unittest -q` passed all 35 tests. The Python 3.12 virtual environment with site packages disabled passed 34 and skipped the Pillow adapter test. The suite covers empty predictions, dark and light backgrounds, diagonal components, tie handling, thresholds, input geometry and binary reference alignment.
- `py -B -m field_lens.photo_pilot` reproduced the four scores using the installed Pillow 12.3.0 and one CPU worker. Git ignore rules cover the generated overlay. No packages or photos were downloaded.

## Ten-photo segmentation comparison

Stage 3.4 added four traces from each folder before running the existing methods. The ten development photos include the original pair and leave 25 distinct photos without a trace. Each photo is 120 pixels wide. The assistant traced visible blades as polygons at enlarged scale and checked the rasterized outlines against the sources. A disconnected lobe in img018 required a revised outline. All ten final references match their original dimensions, have one four-connected foreground component and clear the frame. Thin lobe edges remain approximate and independent human review is pending.

The inventory records five busy backgrounds, four mixed and one simple. Seven targets visibly overlap other foliage, two are uncertain and one is separate. These are visual judgements. Folder labels are provisional, and lighting and plant identity remain unknown for all ten. The results measure outline agreement on selected photos. They cannot establish performance by lighting or on independent plants.

| Development subset | Photos | Colour mean IoU | Grayscale mean IoU |
| --- | ---: | ---: | ---: |
| Original pair | 2 | 0.2254 | 0.2751 |
| Eight additions | 8 | 0.1358 | 0.0488 |
| All cassava-folder photos | 5 | 0.0745 | 0.0929 |
| All other-reference photos | 5 | 0.2330 | 0.0952 |
| Full set | 10 | 0.1537 | 0.0941 |

| Method | Mean pixel precision | Mean pixel recall | Predictions touching the frame |
| --- | ---: | ---: | ---: |
| Colour | 15.39% | 99.49% | 9/10 |
| Grayscale | 10.64% | 41.50% | 9/10 |

Colour had higher IoU on eight images. On img010 it selected 19,119 pixels around an 831-pixel reference. Grayscale missed the entire target in img038. Even a clear border can hide a poor result, as grayscale scored 0.0079 on img020. The next experiment should test how to separate the selected leaf from a large connected patch of vegetation.

### Reproduction and checks

- `py -B -m field_lens.photo_pilot` reproduced the original four scores. `py -B -m field_lens.photo_pilot --expanded` wrote the ten-row gallery and 20 per-method results to `data/private/expanded_segmentation.png` and `data/private/expanded_segmentation.csv`. The gallery hash matched on replay.
- An independent check recomputed all 20 IoU, precision and recall values from pixel coordinate sets and matched the CSV. The four pilot records also matched their expanded counterparts.
- `py -B -m unittest -q` passed all 41 tests, including cohort selection and pixel metric cases. `& '.venv/Scripts/python.exe' -S -B -m unittest -q` passed 40 and skipped the Pillow adapter check. The initial focused tests failed on the missing selection function before it was implemented.

## Single-leaf region growth

Stage 3.5 tested whether a central green starting pixel and a limit on the cost of crossing colour changes could reduce extra foreground. We reused the ten development photos to choose the growth limit. The annotations are approximate, and lighting and individual plant identity remain unknown. Independent evaluation remains pending.

| Method | Mean IoU | Mean precision | Mean recall | Border contact | Extra pixels | Missed pixels |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Colour | 0.1537 | 15.39% | 99.49% | 9/10 | 84,671 | 67 |
| Grayscale | 0.0941 | 10.64% | 41.50% | 9/10 | 39,760 | 7,270 |
| Growth, 35% limit | 0.2310 | 41.95% | 33.48% | 0/10 | 5,775 | 8,105 |
| Growth, 50% limit | 0.2989 | 37.60% | 60.04% | 0/10 | 12,744 | 4,380 |

The percentage sets maximum path cost as a fraction of the shorter image dimension. Means give each photo equal weight. Pixel counts sum over all ten photos. The first limit truncated large leaves, so we tried 50% and retained it for the higher mean IoU and recall. Both limits used the same seed and colour cost. [Algorithm](decisions.md#limit-growth-across-colour-changes).

The final method produced the highest IoU on six photos. Colour led on three and grayscale on one. Growth selected 84.95% fewer extra pixels than colour but missed 4,380 traced pixels. On img026 it improved IoU from 0.2792 for colour to 0.5973. On img018 it selected 194 pixels with zero overlap because the chosen leaf was off centre. A clear border alone cannot validate a prediction. The five cassava-folder photos averaged 0.1979 IoU with growth and the five other-reference photos averaged 0.3999.

### Verification

- Before implementation, `py -B -m field_lens.photo_pilot --expanded` reproduced the saved CSV byte for byte. The new edge-crossing test first failed because the optional `include_growth` argument was absent.
- `py -B -m field_lens.photo_pilot --growth` generated the 50% comparison in `data/private/growth_segmentation.csv` and `data/private/growth_segmentation.png`. All 20 baseline rows matched the expanded CSV. A separate pixel-set calculation verified all 30 IoU, precision, recall and border results. Replaying all three modes reproduced all six report files. One local three-method run took 1.89 seconds including report generation with the interpreter already running.
- `py -B -m unittest -q` passed 46 tests. `& '.venv/Scripts/python.exe' -S -B -m unittest -q` passed 45 and skipped the Pillow adapter. New cases cover missing seeds, exact cost limits, alternate paths, separated leaves, sharp colour changes and preservation of both baselines.

## Photo classification readiness

**Question.** Can we separate training, validation and test plants with shade reserved for test?

**Observed support.** The initial private inventory has 38 rows. All labels came from user folders. All 38 local photos decoded and matched the recorded SHA-256 digests. Three cassava files repeat other files byte for byte. Ten distinct photos influenced segmentation development. The remaining photos are candidates for investigation only. We cannot establish whether they depict new plants.

| Folder or group | Files | Distinct photos | Development | Remaining | Verified labels | Known plant IDs | Known lighting |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cassava | 20 | 17 | 5 | 12 | 0 | 0 | 0 |
| Other reference | 18 | 18 | 5 | 13 | 0 | 0 | 0 |
| Unfamiliar | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

The last three columns count photos among those remaining. No plant assignments were frozen and no classifier was fitted. Photo macro F1 by lighting is unavailable. The unfamiliar false-acceptance rate is undefined because its denominator is zero.

**Collection target.** For a small pilot, seek two sun-only plants per reference class for training and validation, plus one separate plant per class photographed in shade and sun for testing. Add unfamiliar plants for the separate challenge. This exercises the workflow with very few plants and cannot support broad accuracy claims. [Collection example and longer-term target](architecture.md#recording-photos-for-classification).

### Verification

- Before the audit, `py -B -m unittest -q` passed 46 tests. `py -B -m field_lens.photo_pilot --growth` reproduced the existing CSV byte for byte. Mean development IoU remained 0.1537 for colour, 0.0941 for grayscale and 0.2989 for growth.
- `py -S -B -m unittest -q tests.test_photo_readiness` initially failed to import the missing audit module. After implementation all seven cases passed, including changed files, inconsistent records, development copies and lighting across repeated views.
- `py -S -B -m field_lens.photo_readiness` and `& '.venv/Scripts/python.exe' -S -B -m field_lens.photo_readiness` agreed with the independent file and inventory count above. A separate enumeration of all 340 sequences of one to four sun, shade, unknown or unverified views agreed with the expected whole-plant counts.
- `py -B -m unittest -q` passed 53 tests. `& '.venv/Scripts/python.exe' -S -B -m unittest -q` passed 52 and skipped one Pillow-dependent adapter test. `py -B starter.py` still reported both checks passing.

## Exploratory photo classification

**Question.** On the same predicted masks, does adding perimeter and solidity improve agreement with provisional visual labels?

The assistant visually reviewed the 38 files with folder context and recorded notes in the private review CSV before fitting. Three were exact copies and ten had already influenced segmentation. Three more (img013, img021 and img029) showed distant or mixed foliage that made the target uncertain. The remaining 11 images per folder retained their provisional labels. No plant ID, lighting record or verified species was inferred.

The experiment used the fixed centre-seeded growth rule and [five rotating image splits](architecture.md#exploratory-image-splits). One group had six photos, the others four each. The table pools one scored decision per photo per model. A match means agreement with a provisional label. Coverage is the fraction receiving a class decision.

| Model | Distance cutoff | Matches | Disagreements | Reviews | Coverage | Macro F1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Area | Off | 13 | 9 | 0 | 22/22 | 0.5901 |
| Area and shape | Off | 13 | 9 | 0 | 22/22 | 0.5832 |
| Area | Validation | 9 | 4 | 9 | 13/22 | 0.5132 |
| Area and shape | Validation | 9 | 6 | 7 | 15/22 | 0.4727 |

For each class, F1 is twice its matches divided by the sum of actual and predicted counts for that class. A review still counts toward actual support. Macro F1 averages the two class scores equally. After review, area matched 4/11 cassava and 5/11 other references. Shape matched 3/11 and 6/11 respectively. The different distribution explains why the same total matches can give different F1 scores.

**Failure analysis.** On img001 the growth mask joined foliage and both models assigned other_reference. On img022 both assigned cassava to dense ground cover. On img014 area agreed with the folder while shape disagreed. Several masks represent clumps or fragments, so the measured perimeter may describe the segmentation boundary more than the leaf. There are no independent traces for these 22 masks.

The cutoff maximizes validation matches minus disagreements and breaks ties toward more review. In fold 3, neither model improved over accepting nothing on its validation set. Both deferred all four scored photos. Compared with the nearest-class rule, area prevented five disagreements and withheld four matches. Shape prevented three disagreements and withheld four matches. This small experiment gives no evidence of a gain from adding shape. Changes in framing, repeated plants and visual selection could affect the scores. Lighting-specific F1 and the unfamiliar false-acceptance rate remain unavailable.

### Reproduction and checks

- `py -B -m field_lens.photo_experiment` wrote 22 binary masks, a comparison gallery and 44 prediction rows under `data/private/`. An independent calculation using the saved masks and distances scaled in the original feature units reproduced all 44 decisions, cutoffs and the four pooled scores. A repeat run matched all 24 generated files byte for byte and preserved both input CSVs.
- `py -S -B -m field_lens.photo_readiness` excluded the original ten and the 22 exploratory images, leaving three uncertain photos and zero complete plant groups.
- The first new test run failed because the experiment module had yet to be created. After implementation, `py -B -m unittest -q tests.test_photo_experiment` passed eight tests covering split integrity, changed labels and hashes, invalid masks, conflicting reviews and fully deferred folds.
- `py -B -m unittest -q` passed 61 tests, up from 53. `& '.venv/Scripts/python.exe' -S -B -m unittest -q` passed 60 and skipped the Pillow adapter. `py -B starter.py` passed both checks. No new dependencies were installed.

## Paired mask comparison

**Question.** How do automatic segmentation and a traced outline change classification on the same photographs?

The ten previously traced development images include five provisional examples per class. The earlier 22-photo experiment used a different set. The assistant-created polygon traces still await human review. Each [rotation](architecture.md#paired-mask-comparison) uses six training images, two validation images and two scored images. Both versions of each photo stay in the same group. Growth is the original centre-seeded algorithm. Trace is the existing polygon mask. Mean growth IoU against the traces was 0.2989.

### Observed agreement

Each row covers ten photos. The fitting source also supplies validation masks. Nearest counts precede distance rejection. Final counts include only matches that passed the cutoff. Reviews reduce recall in the final macro F1.

| Fit | Score | Model | Nearest matches | Nearest macro F1 | Final matches | Reviews | Final macro F1 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| Growth | Growth | Area | 5 | 0.4949 | 0 | 9 | 0.0000 |
| Growth | Growth | Shape | 6 | 0.5833 | 1 | 8 | 0.1429 |
| Growth | Trace | Area | 8 | 0.7917 | 1 | 9 | 0.1667 |
| Growth | Trace | Shape | 2 | 0.2000 | 0 | 9 | 0.0000 |
| Trace | Growth | Area | 6 | 0.5833 | 2 | 7 | 0.3095 |
| Trace | Growth | Shape | 6 | 0.5833 | 1 | 8 | 0.1429 |
| Trace | Trace | Area | 8 | 0.8000 | 3 | 6 | 0.4167 |
| Trace | Trace | Shape | 9 | 0.8990 | 6 | 4 | 0.7302 |

### What changed on individual images

Using traces throughout changed four shape disagreements into matches (img010, img015, img018 and img026). Five matches remained. The lobed other-reference leaf in img030 changed from a match to a cassava prediction. For area, three disagreements became matches and two remained disagreements.

On img010, growth covered 22.2% of the frame and the trace covered 4.1%. Solidity fell from 0.907 to 0.529 with the trace, reflecting deeper gaps in the outline. On img018, growth had zero overlap with the target yet area still matched the provisional class. A classification match alone cannot demonstrate that segmentation chose the intended leaf.

Switching only the scored mask made the growth-trained shape model match two labels instead of six. The learned means and scales describe the masks used for fitting. The traced outlines can occupy different parts of that feature space. A future segmentation change should therefore include refitting and recalibrating the classifier. The validation pairs are tiny, and the cutoff sent eight of ten automatic shape cases to review. No cutoff was adjusted after scoring.

These ten images influenced the growth algorithm. Tracing can also introduce selection and drawing biases. The evidence suggests sensitivity to segmentation and mask consistency. It cannot quantify the share of errors caused by segmentation, establish generalisation to new plants or support an accuracy claim by lighting.

### Verification

- `py -B -m unittest -q` passed 61 tests before the change. The new test module initially reported a missing implementation. After adding the runner and shared scoring logic, the full suite passed 67 tests. `& '.venv/Scripts/python.exe' -S -B -m unittest -q` passed 66 with one Pillow-dependent skip. `py -B starter.py` passed both checks.
- `py -B -m field_lens.mask_comparison` generated `data/private/mask_comparison.csv` and `data/private/mask_comparison.png`. A separate calculation using the recorded features and training-fold scales reproduced all 80 distances, nearest classes, cutoffs and final decisions. All ten IoUs matched the earlier segmentation report.
- A PowerShell preview using `Select-Object -First 1` ended the output stream early. Running the full command and `py -B -m field_lens.photo_experiment` without truncation succeeded. File hashes were unchanged across the replay for all 38 checked files, including the ten traces, both input CSVs, both new reports and the previous 24 exploratory outputs.

## Point-guided segmentation

The assistant selected one pixel per photo using the existing target descriptions and a grid over the original images. The earlier centre results and traces had been seen. The ten coordinates were fixed in `field_lens/point_trial.py` before running point growth and retained even when a click failed. These are development observations, not a blinded user study.

`py -B -m field_lens.point_trial` compared the unchanged growth budget and colour costs, changing only the seed. Each classifier was refitted on the same rotating six/two/two image splits for each mode. The private CSV contains per-image mask statistics, predictions, validation cutoffs and review reasons.

| Seed | Mean IoU | Zero overlap | Extra pixels | Shape matches before cutoff | Shape reviews after cutoff |
| --- | ---: | ---: | ---: | ---: | ---: |
| Centre | 0.2989 | 1/10 | 12,744 | 6/10 | 8/10 |
| Point | 0.4329 | 1/10 | 10,791 | 3/10 | 10/10 |

IoU increased on eight images. The off-centre target in img018 improved from 0 to 0.3979. The click on img015 produced an empty mask. On img010 and img025 growth reached an edge. On img010 the mask contained 4,480 pixels, only 831 overlapping the trace. Selecting the right leaf can still allow growth into its neighbours. The other seven point-guided shape predictions exceeded their validation cutoffs. The area model also matched three labels before the cutoff and deferred nine afterwards. Retain point selection as an inspection tool.

## Illustrated release benchmark

This is a synthetic integration test. The assistant authored procedural leaf illustrations using the original manifest's plant IDs, classes and assignments. They are separate from the original 16×16 drawings. Four sun views fit each model, three other sun views set cutoffs, and five test views cover two familiar plants in both lighting conditions plus one unfamiliar plant in shade. The renderer changes brightness and background while holding each plant's geometry fixed. Reference masks come from the rendered foreground alpha. Only RGB pixels enter segmentation. Each 720×540 illustration is evaluated on a 256×192 grid.

`py -B -m field_lens.evaluation` gave the following observations. Counts and mean IoU in the table cover familiar cases. The unfamiliar challenge is separate.

| Lighting | Features | Plants / views | Mean IoU | Macro F1 | Reviews | Unfamiliar accepted as cassava |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Sun | Area | 2 / 2 | 0.9466 | 0.000 | 2 | No challenge |
| Sun | Area and shape | 2 / 2 | 0.9466 | 1.000 | 0 | No challenge |
| Shade | Area | 2 / 2 | 0.9587 | 0.000 | 2 | 0/1 |
| Shade | Area and shape | 2 / 2 | 0.9587 | 1.000 | 0 | 1/1 |

Area deferred every test case including the unfamiliar one. The shape model matched all four familiar views and also accepted the valid unfamiliar mask (s12) as cassava. Its IoU was 0.9317 and distance 2.356, inside the 3.138 cutoff. The gallery ranks it first by shape distance. Similar outlines can fool a nearest-centroid classifier even with high mask overlap. The demo does not estimate performance outdoors.

One CPU run on Windows using Python 3.14.6 and Pillow 12.3.0 took 3.435 seconds for all 12 renders, segmentation, fitting and scoring after interpreter startup. A repeat peaked at 2.93 MiB of Python allocations tracked by `tracemalloc`. This excludes browser memory and some native allocations. No total RAM or latency guarantee is implied.

### Notebook and release checks

- An early renderer produced a 240×180 reference for a 256×192 prediction. The alignment check rejected it. The renderer now uses the shared pilot grid for the reference.
- `py -B -m unittest -q tests.test_notebook` passed six local HTTP integration tests. They cover file limits, invalid input, origin checks, selected points, the unknown challenge, single-use correction tokens and the CSV projection. A separate SQLite close/reopen check recovered the saved correction. Browser inspection confirmed the illustration and an uploaded image with an edge-contact warning.
- `node --check field_lens/web/app.js` passed. Node is only a development syntax check. The application loads no remote browser dependencies.
- `py -B verify_release.py` first encountered a Windows permission error creating a file under a restricted temporary directory. The staging directory now inherits project permissions. The verifier extracted 48 allowlisted files, passed both starter examples, ran 74 tests with Pillow and passed 67 with seven skips without site packages. The clean illustrated evaluation reproduced the scores above. The verifier uses a local socket for HTTP tests, with no external service.
- The user supplied the downloaded photos and folder groupings. The assistant reviewed the images, traced approximate outlines, selected points, implemented the algorithms and ran the measurements. Neither the provisional labels nor the synthetic examples are independent botanical verification.
