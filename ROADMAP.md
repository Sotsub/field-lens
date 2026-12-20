# FieldLens roadmap

Start with labelled silhouettes and advance to phone photos when suitable local data and tools are available. Each milestone records commands, results and failure cases in [Experiments](docs/experiments.md) and updates the local `STATUS.md` handover. [Architecture](docs/architecture.md) defines the data contract and evaluation plan.

## Milestones

- [x] **0 — Assessment.** Confirm the standalone Git root and local interpreters. Run the starter and record the results, offline design and next acceptance check.
- [x] **1 — Mask IoU.** Implemented and verified overlap scoring for small binary masks, including explicit missing-mask results, blank masks and invalid input. Documented the plant and lighting split contract before any image processing. [Verification](docs/experiments.md#milestone-1--mask-iou).
- [x] **2 — Silhouette baseline.** Compared area and scaled shape centroids on 12 fictional masks with frozen plant groups, held-out shade, mask quality checks and validation-only distance cutoffs. [Observed results](docs/experiments.md#milestone-2--synthetic-silhouettes).
- [ ] **3 — Local photo pipeline when data is available.** Collect labelled plants across two settings and annotate a subset with reference masks. Resize to a 256-pixel maximum side and preserve aspect ratio. Compare colour thresholding with grayscale contours on the same annotations. Flag clipped and overlapping leaves. Re-evaluate the baselines on photo-derived masks, including the held-out lighting condition and unfamiliar plants.
- [x] **4 — Review notebook.** Implemented local image upload, automatic and point-guided masks, a labelled nearest reference, review reasons, separate SQLite corrections and allowlisted CSV export. Verified valid and invalid requests through the loopback interface.
- [x] **5 — Evaluation and local portfolio release.** Packaged the simulated sun-and-shade demo, review gallery, area-versus-shape comparison, [resource measurements](docs/experiments.md#illustrated-release-benchmark) and reproduction instructions. Tested a fresh extraction without private data, remote services or sibling projects. Public posting remains a separate user decision.

## Optional experiments

- Compare a small random forest with and without texture on the same frozen test plants if suitable local dependencies, useful photo data and enough CPU capacity are available.
- Consider a small convolutional model after evaluating the simpler photo methods. Record the question it would answer, the resource costs and the existing baseline before pursuing it.
- Consider UCI Leaf as a separate descriptor benchmark if it is already available locally and its provenance and usage terms can be verified. Report its results separately from the cassava photo evaluation.

## Evidence required for photo claims

- [x] Inventory the first local photo batch and flag byte-identical copies. Folder labels are provisional.
- [x] Trace one pilot leaf per folder and verify the two binary masks against the source grids.
- [x] Compare colour and grayscale segmentation on both private traces and inspect border contact and overlay errors. [Pilot results](docs/experiments.md#two-photo-segmentation-pilot).
- [x] **3.4 — Expanded annotations.** Trace eight more leaves, record scene and quality notes, and rerun the original rules across ten photos. [Comparison](docs/experiments.md#ten-photo-segmentation-comparison).
- [x] **3.5 — Improve segmentation.** Evaluated centre-seeded region growth against both original methods on the same ten photos. Compared IoU, extra foreground, missed leaf pixels and border contact. [Results](docs/experiments.md#single-leaf-region-growth).
- [x] **3.6 — Inventory audit.** Verified the files and counted distinct photos outside development. None of the 25 remaining photos has the records needed to establish independent plant groups. [Audit results](docs/experiments.md#photo-classification-readiness).
- [x] **3.6 — Exploratory photo classification.** Reviewed 38 files, generated predicted masks and compared area and shape on the same 22 provisionally labelled images with five rotating splits. [Results](docs/experiments.md#exploratory-photo-classification).
- [x] **3.6 — Paired mask comparison.** Compared automatic and traced masks on the same ten development photos. Measured the effect of changing only the scoring mask and of refitting both classifiers. [Results](docs/experiments.md#paired-mask-comparison).
- [x] **3.7 — Point-guided segmentation.** Fixed ten points from the original images, replayed region growth and compared the same folds. [Results](docs/experiments.md#point-guided-segmentation).
- [ ] **3.6 — Independent photo classification.** [Collect verified plant groups](docs/architecture.md#recording-photos-for-classification), check independence and freeze assignments by plant with shade held out. Exclude the 32 development images and related plants. Compare area and shape centroids on predicted masks. Keep unfamiliar plants for testing only.

- [ ] Record reference-mask IoU and macro F1 by lighting, including group and image counts and the number of abstentions.
- [ ] Report unfamiliar plants accepted as cassava with a numerator and denominator. Make blank or otherwise unusable masks trigger review.
- [ ] Compare methods on the same held-out plants and show where segmentation or classification failed.
- [x] Limit the release package to original simulated examples and disclose dataset size, splits, limitations and workflow contributions. Keep all real-photo evaluation items open until verified data exists.
