# P01 / FieldLens

Open only field-lens in VS Code. Run py -B starter.py or use your existing Python 3.10+ executable. Expect two PASS lines. Review starter.py before altering it. No package installation is needed.

Check git rev-parse --show-toplevel if Git is installed. If the path is a parent, move to a fresh copy outside that repository. If Git reports no repository, you may run git init -b main inside field-lens only. Publishing is optional.

## Setup prompt

Read AGENTS.md, docs/brief.md, ROADMAP.md and STATUS.md.
Work only in this project. Confirm its ID, folder, Git root and diff.
If a parent repository owns this folder, stop and explain.
Run starter.py with an available Python 3.10+ interpreter.
Explain the two checks, their limits and the business problem.
Propose a small local architecture and a single acceptance test.
Use existing tools and fictional fixtures. No external calls,
downloads, purchases, Git pushes or paid infrastructure.
Preserve my existing changes. Update STATUS.md with actual results.
Stop after planning and show the next implementation prompt.

## First implementation prompt

Compare two masks by intersection over union. Add a missing-mask test and specify how to split by plant before implementing the image pipeline. Use only this repository and available offline tools. Draw binary masks on a small grid. Compare contour area and a nearest-centroid rule. Keep the scope small. Add one failure test and show the result.

## Resume

Read the brief and current status. Reproduce the last verified check.
Implement the next unfinished item only. Add an edge case that fails
before the change. Run the affected tests. Explain the fix and show
the observed output. Record blockers and the next step in STATUS.md.
Keep the project offline. Suggest a commit message and stop.

## Review

Review this project as an interviewer. Trace one input to the output.
Find unsupported claims, data leakage, brittle assumptions, hidden
downloads and missing tests. Reproduce the most important issue.
Explain the trade-off and propose the smallest repair. Do not edit.

## Manual route

If access is unavailable or would cost anything, use the checklist in ROADMAP.md without an assistant. Read the first example, write down the expected output and add a separate test before changing the code. No paid services are permitted.
