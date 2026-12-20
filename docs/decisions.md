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

## Single-leaf segmentation baselines

For the colour rule, a pixel passes when twice its green channel minus its red and blue channels exceeds 20 on the 8-bit RGB scale. This fixed threshold tests a simple greenness signal. The grayscale rule converts each pixel to luminance and uses Otsu's threshold, which separates two brightness groups by maximizing their between-group variance. The majority group on the image border supplies a background estimate. A flat grayscale image yields an empty prediction.

Both rules keep the largest region connected through horizontal or vertical neighbours. The boundary of the selected region defines the outline and interior holes are preserved. Equal-size regions use raster scan order. This shared step makes the methods comparable and exposes an important assumption: the selected leaf must form the largest candidate region. Only the scorer sees the manual reference. Border contact is a review flag because it can indicate a clipped leaf or a merged background region.

## Keep the two-photo and ten-photo comparisons reproducible

Freeze both ID lists so a new annotation cannot silently change a historical score. Select one visible blade per photo and exclude the stem and adjacent leaves from the trace. The background and overlap notes describe the scene and stay outside prediction. Record whether the traced target is clipped independently of predicted border contact.

IoU alone hides the difference between missing part of a leaf and selecting too much background. Pixel precision divides the intersection by predicted area. Recall divides it by traced area. Average scores per image to give each leaf equal weight. A blank prediction against a traced leaf gets zero IoU and recall, with precision left undefined. The two fixed cohorts require nonblank references.

## Limit growth across colour changes

The original colour method often joins several leaves into one large region. A second rule starts at the green pixel nearest the image centre whose four direct neighbours are also green. This removes isolated seed candidates. Equal distances favour the first pixel in row order. If the image has no eligible seed, the method returns an empty mask for review.

Treat green pixels as points in a graph with horizontal and vertical links. Each link costs `1 + (jump / 32)²`, where `jump` is the largest absolute red, green or blue channel change between the two pixels. One step across a uniform region costs one unit. A jump of 32 intensity levels costs two units, and a jump of 64 costs five. These are design choices for the development experiment.

Dijkstra's algorithm uses a priority queue to visit the cheapest reachable points first. This lets a path go around a high-contrast spot. Include a pixel if its cheapest path from the seed costs at most half the shorter image dimension. The final limit recovered more leaf pixels than the initial 35% limit on the development set. The four-neighbour grid has at most four links per pixel, giving worst-case time proportional to N log N and extra space proportional to N for N pixels.

The centre assumption fails when another leaf is closer to the centre. A limited growth distance also makes border contact less likely by construction. Evaluate the predicted region against the trace even when it clears every border.

## Count plants before fitting photo classifiers

A file hash identifies exact copies even when filenames differ. Crops and other views of the same plant can have different hashes. A classifier evaluated on a second view of a training plant could exploit its particular shape or background and give an optimistic score. We therefore count distinct content first and group the remaining captures by documented plant identity. A folder assignment stays provisional until a separate verification record exists.

Exclude the ten photos used to choose the region growth limit and any known views of those plants. Never infer that a new filename proves independence. Conflicting records for identical content or different labels for one plant stop the audit. An incomplete view prevents the plant from being counted as fully documented, since an unknown lighting condition could be shade. The counts describe available evidence only. The audit neither assigns splits nor changes the inventory.

## Separate exploratory agreement from plant identification

The existing downloads support a comparison of two feature sets on the same predicted regions. Keep visual judgements in a private table alongside their sources. The reviewer saw the folder assignments, so visual agreement provides weak supervision. Neither the apparent leaf shape nor model output verifies species. Reserve all 22 images used for this comparison as development data in future audits.

Five rotating groups let every image receive a prediction from a model fitted on other photos. The small validation groups make cutoffs sensitive to individual examples. Report nearest-class decisions alongside thresholded ones to show the cost of abstaining. A review can prevent a wrong guess and can also withhold a correct guess. Use the same segmentation method and splits to isolate the contribution of shape.

## Control the mask source during fitting and scoring

Use the existing ten polygon traces for a paired diagnostic. A comparison against the separate 22-photo run would change the subjects and mask source together. The ten photos already influenced growth settings, so this measures behaviour on development examples.

Changing only the scoring outline holds feature scaling, class means and the review threshold fixed. Changing both training and scoring outlines also changes what the classifier learns. Keep both comparisons because a model fitted on merged foliage may interpret a carefully separated leaf as a very different shape. Report decisions before and after distance rejection because each validation fold contains only two photos. Trace selection, outline style and provisional labels can all influence the result.

## Keep point selection explicit

An exact click is easy to reproduce. Silently moving a click to another green region could choose a neighbouring plant. Return a review on a non-green seed and let the user retry. Both modes use the same colour predicate and path budget. Better overlap does not guarantee more accurate classification, so the notebook keeps both options.

## Ship an offline demonstration

Use the existing Python runtime, Pillow, SQLite and browser. A framework or hosted service would add dependencies without improving a single-user, one-worker workflow. SQLite gives transactional review storage and a stable schema. An explicit CSV projection limits accidental disclosure. Corrections require separate review before any future training.

The shareable examples are original procedural illustrations. Lighting changes colour values while geometry stays fixed. This isolates a simple input change and permits known masks without redistributing downloaded photos. Controlled illustrations omit outdoor clutter, camera noise and much biological variation. A public accuracy claim would need independent real captures.

Keep the two centroid baselines. The current environment lacks scikit-learn and the real dataset lacks independent groups. The optional forest, texture and convolutional comparisons remain future work. A lobe counter would be sensitive to merged blades and jagged boundaries on the present thumbnails.
