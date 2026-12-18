# P01 / FieldLens

**Repository**   field-lens     /     **Role links**   T03, T06

Can a phone photo distinguish cassava from an unfamiliar plant? Build a field notebook that outlines the leaf, explains the match and asks for review when the evidence is weak.

**Tools to consider**   Python, OpenCV, scikit-learn

**Offline route**   Draw binary masks on a small grid. Compare contour area and a nearest-centroid rule.

### Data and scope
Use your own labelled cassava photos and nearby plants. Aim for 30 distinct plants per group across two settings. UCI Leaf offers generic shape descriptors for a separate benchmark. Never treat another species as confirmed weed.

### Build sequence
1. Create a manifest with plant ID, capture session, crop label and mask. Hold out complete plants and one lighting condition. Remove photo location metadata.

2. Resize to 256 pixels. Trace a few masks manually, then compare simple colour thresholding with a grayscale contour method. Flag clipped or overlapping leaves.

3. Extract area, perimeter, solidity and lobe count. Train a nearest-centroid classifier, then compare a small random forest with and without texture. Tune a reject threshold on validation photos.

4. Build a local upload page with the mask overlay, closest reference and uncertainty. Store corrections separately. Export a compact CSV of reviewed images.

5. Compare the same held-out plants across all versions. If local tools allow, add the tiny convolutional model on page 9 of the guide. Show a gallery of uncertain cases sorted by score.

### Acceptance tests
Score mask IoU and class macro F1 by lighting. Count unfamiliar plants accepted as cassava. A blank mask must trigger review. Never turn a class prediction into a treatment instruction.

**Show on GitHub**   Demo the same leaf in sun and shade. Publish a gallery of mistakes and an ablation table showing what shape adds. Start with 12 small images or hand-drawn silhouettes.

> **First Codex task**   Compare two masks by intersection over union. Add a missing-mask test and specify how to split by plant before implementing the image pipeline.

## Source and limits

[UCI Leaf](https://archive.ics.uci.edu/dataset/288/leaf). Use local examples when data is unavailable. Cite original sources and identify simulations.

## Related role skills

- AI-Native Full-Stack Developer
- AI Systems & Automation Engineer
