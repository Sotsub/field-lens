# FieldLens design decisions

## Start with binary masks and an area baseline

Use fictional silhouettes and the standard library for the first two implementation milestones. The set operations in the starter make IoU easy to calculate by hand. Evenly sized grids make cell areas directly comparable while we test the feature calculations. An area-only classifier asks whether size and coverage already explain the result before we add perimeter and solidity. An image library becomes useful when the project starts decoding camera photos and extracting contours.

## Keep mask quality and overlap separate

Compare aligned grids cell by cell so the geometry stays explicit and the metric needs only two counters. Foreground agreement excludes shared background, which would otherwise dominate a small leaf on a mostly empty grid. Validate the shape first, since pairing rows and cells in Python would silently stop at the shorter input. Use an immutable score-and-reason result to distinguish a measurable zero, an empty union and a missing annotation. This lets the evaluator count a blank prediction against an annotated leaf as zero while omitting unavailable pairs from the mean and reporting those omissions. Raise invalid data as a separate error so a corrupt mask can be corrected before scoring.

## Use a modular Python package and a CLI

Keep input and output at the boundary of small testable functions and add modules as behaviour appears. The CLI is easy to reproduce in PowerShell and gives us a way to run the pipeline without a web server. A single script suits the current two examples. It becomes harder to test when decoding, features, scoring and file updates are mixed together. A separate prediction service and database would add operational overhead to a one-user notebook. Revisit storage when the correction step has real requirements for writing and recovering records.

## Hold out plants and a lighting condition

Split by plant because photos of the same leaf can share shape, background and capture artefacts. A random split by image would mostly answer how the model performs when it has already seen similar views. Reserve one lighting condition in test to measure a specific change in capture conditions. This uses more of the small dataset for testing and may leave some groups with too few plants. Report support before interpreting the comparison.

## Use nearest centroid with an explicit review result

A centroid is the average feature vector for a reference group. The distance and feature values are simple to inspect. A random forest can model interactions between features but adds a dependency, and tuning needs more validation evidence. A fixed review threshold can help manage false matches, but unfamiliar plants can fall close to a centroid. Track those cases separately, and keep quality failures such as a blank mask on the review path regardless of the distance rule.

## Measure outline geometry on unit squares

The area baseline uses foreground cell count divided by grid cell count. The shape model adds exposed edge count divided by the square root of foreground area and foreground area divided by convex hull area. Doubling the linear size of a drawing doubles its ideal perimeter and quadruples its area, so the perimeter ratio reduces sensitivity to scale. The hull uses the outer corners of filled cells. Sorting those corners and following the outer turns constructs a convex polygon, whose area comes from the shoelace formula. A concave outline leaves empty space inside that polygon and lowers solidity. Grid resolution still affects these measurements. Lobe counting remains experimental.

## Freeze the comparison before evaluating

The fixture manifest stores the split explicitly so both rules see the same plants. Each synthetic training plant contributes one drawing. Standardize each feature by subtracting its training mean and dividing by its training population standard deviation. Omit constant axes. Average the resulting coordinates in each class and use ordinary Euclidean distance to select the closest class. In one dimension, standardization rescales the distance while preserving nearest-class ordering.

Missing, blank and border-touching masks go to review. A tied nearest distance also produces review. For each model, try each distinct usable validation distance and the option to reject everything. Give a correct acceptance one point, an incorrect acceptance minus one and a review zero. Pick the highest total with the smallest cutoff on ties. Accept distances equal to the cutoff, using full precision. This explicit utility makes the coverage trade-off reproducible. With three validation drawings the cutoff remains sensitive to individual samples. The unfamiliar example stays in test throughout.

## Installed Codex skills for later milestones

These skills are available in the session catalog. The assessment used the project brief and local verification commands.

| Skill | Suggested use |
| --- | --- |
| `ecc:architecture-decision-records` | Update the decision record after testing a segmentation method, dependency or storage approach. |
| `ecc:python-testing` | Structure deterministic `unittest` fixtures and cover failure paths in the first mask milestone. |
| `ecc:mle-workflow` | Keep manifests, splits, training settings and model comparisons reproducible once the first baseline exists. |
| `ecc:benchmark-methodology` | Compare candidate methods on a frozen split and record measured errors and resource use. |
