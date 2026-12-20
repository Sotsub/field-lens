# FieldLens architecture

## Scope and boundaries

FieldLens is a local notebook for one user and one CPU worker. Given one leaf, it should show its mask, offer a shape-based match when the evidence supports it and surface ambiguous inputs for human review. The model measures similarity to reference groups. A distance in the chosen features carries no calibrated probability of species identity.

## Design

The Python package exposes command-line experiments and a local HTTP interface. The browser and evaluator use the same segmentation, feature extraction and classification functions. The data adapters decode local inputs and pass grids or plain Python values to the core.

```text
Drawn mask ----------------------+
                                 +-> validate mask and check quality
Local photo -> resize -> segment +           |
                                             +-> needs review if unusable
                                             |
                                             v
       features -> classifier -> review threshold -> result and reason

Manifest -> split by plant and lighting -> fit on training
         -> tune on validation -> evaluate on frozen test groups
```

The project uses `argparse` for command-line options, `csv` and `pathlib` for local files, `math` and `statistics` for the model and `unittest` for regression checks. The notebook reports mask failures by reason and rejects malformed uploads. Keep absolute paths, identifying labels, image metadata and payloads out of logs and exports. A malformed manifest or invalid split stops an experiment before fitting.

## Local review notebook

The standard-library HTTP server listens only at `127.0.0.1` and processes one request at a time. It serves an explicit set of HTML, CSS and JavaScript files, with no external assets. The handler checks host and origin, requires a custom header for writes, bounds request sizes and suppresses request-path logging. This is a single-user local tool. Keep it off shared networks.

The browser posts the image bytes without its filename. Pillow accepts single-frame JPEG and PNG, checks the pixel budget, accounts for EXIF orientation and strips source metadata from the display copy. The analysis grid remains at most 256 pixels per side. Browser coordinates map into that grid. A selected green pixel replaces the automatic seed and leaves the existing growth costs unchanged. A non-green point produces an empty mask for review. Edge contact also triggers review. Overlap is flagged by the reviewer.

The shape model uses coverage, normalized perimeter and solidity. The nearest reference minimizes Euclidean distance to an actual training measurement after scaling each axis by its training standard deviation. The decision compares distances to class centroids. Both views use one training space. Uploaded inputs always require confirmation because the packaged training set is synthetic and the optional local labels remain provisional.

In private photo mode, four existing exploratory folds supply provisional references and fold five supplies the cutoff. These are development examples. The illustrated benchmark always uses its own frozen plant split. A click on a demo creates an interactive analysis without modifying the benchmark.

SQLite stores the user's review separately from training data. A short-lived random token identifies one of the latest 64 analyses. A successful save consumes the token. The server records its own model decision, anonymous source ID, lighting, selection mode, overlap, distance, reason and correction. A local SHA-256 fingerprint links repeat uploads without retaining their pixels. CSV export uses a fixed list of columns and omits that fingerprint.

## Data and privacy

- **Silhouettes.** Begin with approximately 12 hand-drawn examples on a 16×16 or 32×32 grid. Include simple lobed and unlobed shapes, repeated views within plant IDs and a similar-looking unfamiliar shape. Use separate tests for missing, blank and malformed masks. Commit synthetic, shareable fixtures only at this stage.
- **Photos.** Aim for 30 distinct plants per reference group across two settings. Count an individual plant once even with multiple photos. Label the reference groups `cassava` and `other_reference`. Reserve wholly unfamiliar types of plants for a separate challenge set. Capture a dominant leaf with space around the outline. Annotate a subset with manual reference masks and include hard cases in evaluation.
- **Manifest.** Use a local CSV with `sample_id`, `plant_id`, `capture_session_id`, `label`, `lighting`, `setting`, `image_path` and `mask_path`. Paths are relative to a defined local data root. An empty mask path signals a missing annotation. An existing all-zero mask records an empty annotation. Validate IDs, allowed labels, path containment and matching dimensions. Record the provenance of reference masks.
- **Privacy.** Keep source photos in `data/raw/` and local manifests, identifying metadata, predictions and corrections in `data/private/`. Remove location and other identifying metadata from photo copies before processing or sharing. Check public exports for identifying filenames and visible details. Use synthetic or explicitly shareable, metadata-stripped assets in demos.

### Recording photos for classification

Keep the originals under `data/raw/` and the inventory at `data/private/photo_inventory.csv`. Preserve the existing columns and sample IDs. Give each new view a unique `sample_id`, a project-relative `image_path` and the lowercase SHA-256 of the file. For example, to get the digest for a local file in PowerShell, use `(Get-FileHash -Algorithm SHA256 'data/raw/example.jpg').Hash.ToLowerInvariant()`.

- Keep `label_source` as the provenance of the label. Add an optional `label_verified` column and enter `yes` only after checking the class against a reliable source record or a knowledgeable grower. Keep the supporting notes private. A folder name or model prediction alone is insufficient. Missing verification defaults to unverified.
- Use the same non-identifying `plant_id` for every view of one physical plant, including different leaves and dates. Use globally distinct IDs across classes. Use `unknown` if you cannot establish identity. Never assign one ID per download by default.
- Record `sun` or `shade` in `lighting` at capture or from a documented source. Leave uncertain values blank or `unknown`. Record `capture_session_id` and `setting` for the later split review. Keep the location general and omit GPS coordinates.
- Label known reference groups `cassava` and `other_reference`. Use `unfamiliar` for independently identified plants from types deliberately excluded from the references. Keep these examples out of fitting and tuning. An unverified download does not automatically qualify.

Here is an illustrative collection plan for **one** reference class. Repeat it with different IDs for the other class. Each row represents one physical plant.

| Plant | Views to collect | Planned use |
| --- | --- | --- |
| A | One sun view | Fit the reference |
| B | One sun view | Tune the review threshold |
| C | One shade view and one sun view | Test both views together |

The six plants and eight photos in this example can exercise the split if the masks are usable. The sun view of each test plant enables comparison under both lighting conditions. Collect additional unfamiliar plants separately. Aim for 30 distinct plants per reference group across two settings for the broader study. Trace a subset in each lighting condition for IoU.

Run `py -S -B -m field_lens.photo_readiness` after changes. It reads the inventory and checks each file in 64 KiB chunks. It excludes the ten segmentation and 22 exploratory development photos by content and any known views of those plants. The remaining field counts are independent. A plant contributes to the complete counts only when every recorded view has a verified label and known lighting. A plant with any shade view is reserved for test. Check for related views, unknown development identities, shared sessions and poor masks manually before freezing a split.

### Exploratory image splits

The private `exploration_review.csv` pairs each `sample_id` and `sha256` with a `provisional_label`, `disposition` and `visual_note`. The four dispositions are `explore`, `development`, `duplicate` and `uncertain`. The runner checks the selected IDs, hashes and labels against the inventory. It rejects duplicate content, repeated known plants and overlap with the segmentation set. Unknown identities can still hide repeated plants.

Within each provisional class, sort by content hash and deal the images into five groups in rotation. This keeps both classes in each group and makes the split independent of CSV order. For each scored group, the next group in cyclic order sets the review cutoff and the other three fit the model. Each image gets one out-of-fold prediction per model. The same image can contribute to training in another rotation.

Use the fixed growth rule on RGB pixels, then measure the predicted mask once. Each rotation fits its own scaling and class means using training images only. The report shows the nearest class and the decision after applying the validation cutoff. A cutoff of `-inf` means the validation rule chose to send every case to review. No images or labels from this run qualify as independent plant-level test evidence.

### Paired mask comparison

`field_lens.mask_comparison` uses the ten fixed segmentation development IDs. It verifies original file hashes and unique content, checks for repeated known plants and requires a usable binary trace aligned to each photo. The automatic growth rule sees only RGB data. Trace pixels are read separately and resized by nearest neighbour onto the same grid. A blank or clipped prediction stays in the comparison as a review. An unusable trace invalidates the pair and stops the run.

Each of five folds contains one image from each provisional class. For a given rotation, use six photos to fit a centroid model, two for validation and two for scoring. The two versions of a photo always share the same role. Fit and validate using one mask type, then pass each of the two scoring masks through the same fitted model and cutoff. Repeat with the other training source. Both area and shape use these assignments. Ten photos times two fitting sources, two scoring sources and two models gives 80 decisions. Only ten image identities contribute evidence.

## Processing and modelling

1. **Validate masks.** Require a non-empty rectangular grid with binary values and matching geometry for comparisons. Keep missing and all-background states distinct. A blank or missing input to the classifier triggers review before feature extraction.
2. **Measure overlap.** IoU divides the number of foreground pixels shared by the candidate and reference by the number present in either. Exactly one blank mask gives zero when the other has foreground. Two blank masks have an empty union. Record unavailable IoU for a missing mask or empty union, with separate reasons. Invalid values or mismatched sizes are input errors.
3. **Prepare photos.** Resize to a maximum side of 256 pixels while preserving aspect ratio. Compare colour thresholding and grayscale contour extraction on the same traced reference masks. Use a shared evaluation grid and nearest-neighbour resizing for binary labels. Start with border contact as a clipping flag and capture confirmed overlaps as a quality flag. Evaluate automatic overlap detection when enough examples are available.
4. **Extract features.** Grid contour area is the total area enclosed by the foreground cell boundaries with holes subtracted. The foreground cell count gives that area. Divide by grid area to compare coverage across grid sizes. Count exposed cell edges for perimeter and use a scale-normalised form for shape comparison. Solidity divides the area by its convex hull area, which is the area of the smallest convex outline that encloses the shape. Use consistent geometry for both areas. Keep lobe count experimental until a repeatable rule can distinguish lobes from jagged mask edges.
5. **Fit and compare.** For the area-only baseline, compute the average coverage of each class on training data and assign the new example to the class with the closest average. For the shape version, use training-only feature means and scales, omit constant features and compute each class’s mean feature vector. Then pick the closest class centroid by Euclidean distance. Scaling prevents a numerically larger feature from dominating just because of its units. The notebook can also show the nearest actual reference example from the chosen group.
6. **Defer weak cases.** Use validation plants to pick a distance cutoff and record the trade-off between accepted cases and errors. Apply the frozen cutoff alongside the quality checks at test and inference time. Return a reason such as `missing_mask`, `empty_mask`, `clipped_leaf` or `distance_above_threshold`. A nearby unfamiliar shape can still pass the cutoff, so measure those false accepts separately.

## Implemented mask metric

`field_lens.masks.mask_iou(candidate, reference)` accepts aligned, rectangular grids of integer `0` or `1` values or booleans. `None` represents an absent grid. With two present grids, row and column counts must match. The metric checks shape and values before counting. It raises `ValueError` for malformed input, even if the other grid is absent, so an input error remains visible.

| Mask pair | Score | Reason |
| --- | --- | --- |
| Foreground in either valid mask | Intersection divided by union | `None` |
| Two all-zero grids | `None` | `empty_union` |
| Candidate absent | `None` | `missing_candidate` |
| Reference absent | `None` | `missing_reference` |
| Both absent | `None` | `missing_both` |

The implementation counts corresponding cells directly after validation. It takes time proportional to the number of cells and uses constant extra space beyond the input grids. The metric returns the same result for the same inputs and leaves any logging to the caller, which can attach dataset or sample context. A zero overlap score remains available for segmentation evaluation even when the prediction workflow should review an empty mask.

## Split and evaluation

The silhouette runner reads fixed assignments from the manifest, checks split and label consistency by plant, and visits samples in stable ID order. The checked-in synthetic split implements the following contract.

1. Assign a stable `plant_id` to each individual and a unique `sample_id` to each capture. Group near-duplicates, and keep shared capture sessions or nearly identical backgrounds together when feasible.
2. Choose the held-out lighting condition before fitting or tuning. Assign any plant that appears in that condition entirely to test. For example, when shade is reserved and Plant A has both sun and shade captures, both captures go to test.
3. Assign the remaining plants deterministically by ID to training, validation and, when there is enough support, additional test groups. Save the explicit plant-to-split assignments. Fit features and centroids on training plants, tune the review threshold on validation plants and replay the same frozen test assignments across versions.
4. Check that no plant appears in multiple splits and that the held-out lighting condition appears only in test. Report distinct plant and sample counts by label and lighting. If the split leaves too few independent plants, describe the gap and collect more examples before interpreting scores.

- **Unit checks.** Exercise normal, boundary and failure paths with known masks. Check partial overlap, identity, disjointness, symmetry, one blank, both blank, missing masks, mismatched dimensions and non-binary data. Check known feature values, deterministic ties, threshold boundaries and plant and lighting disjointness as those features land.
- **Integration checks.** Run from a small manifest to a reproducible prediction and review record. Verify blank masks, unreadable files and malformed rows. For the notebook, check upload limits, the overlay, correction persistence and the CSV export.
- **Segmentation.** Report mean mask IoU by lighting and list the numbers of scored pairs, undefined pairs and missing annotations. A failed empty segmentation against a positive annotation contributes zero.
- **Classification.** On test plants with known reference-group labels, report macro F1 overall and by lighting. Macro F1 averages each class’s F1 equally. Count reviews as misses for their true class. Report coverage, the fraction of cases accepted, and a confusion table with a review column. Disclose strata that lack support for a class.
- **Unfamiliar plants.** Report the count and fraction accepted as cassava out of all challenge inputs. Include the number of valid masks, quality failures and reviews so the denominator is interpretable. Show representative false accepts and false reviews with ground truth and review scores.
- **Comparison.** Use the same test plants across versions. Compare area alone with the full shape set. Report plant and image counts by lighting. Measure local runtime and memory alongside the input sizes and interpreter version.

## Stack, resources and limitations

The photo runner uses fixed IDs for the original and expanded development sets. It checks the selected inventory rows for duplicate content and verifies each photo against its inventory hash. The default `segment` call returns the colour and grayscale masks. The `--growth` run evaluates the ten development photos with `include_growth=True`, adding a third mask that grows from a central seed. All methods receive only RGB pixels and dimensions. The evaluator reads the trace after prediction, checks alignment and binary values, then records pixel counts, IoU, precision, recall and predicted border contact. Each run writes a separate gallery and CSV in the ignored private directory.

The core uses the Python standard library. The photo pilot uses Pillow in the existing system interpreter for decoding, resizing and rendering an overlay. The Python 3.12 virtual environment can run all three segmentation algorithms on RGB bytes. The photo adapter caps the long side at 256 pixels, preserves aspect ratio and leaves smaller images at native resolution. It uses nearest-neighbour sampling for binary references. scikit-learn remains optional for a future random forest.

The machine has 8 GiB of installed RAM and exposes four logical processors. Design for Windows 10 compatibility and one CPU worker. Process one small image at a time and keep compact features and metadata in memory. A 256×256 RGB image takes 192 KiB of packed pixel data, and a one-byte-per-pixel mask adds 64 KiB. Python objects, image decoding and intermediate buffers have additional costs. Pipeline runtime and memory use are pending measurement. This phase requires no additional spending or downloads.

Lighting, backgrounds, clipping, occlusion and segmentation mistakes can distort downstream features. Mask coverage changes with camera framing, so the area-only baseline can also pick up systematic differences in camera distance. Similar shapes can produce a strong match for an unfamiliar species. A small dataset can make results unstable, and repeated photos of the same plant can exaggerate apparent generalisation. Compare simple baselines, hold out whole plants and inspect failures before increasing model complexity.
