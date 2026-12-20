# RoboBrief v0.10 — two editorial modes
Based on the v0.9 update package. Apply as an overlay; do not replace docs/feed.json or existing videos.

- Research mode: sample multiple project clips, select only relevant and non-overlapping ranges; use figure/animation/verified metric cards between clips. Prefer a suitable original shot at the opening. Third-party clips are streamed on device, not rehosted in GitHub Pages. Source failure falls back to the original generated scene.
- Animation mode: use paper-specific sequential visual plans, dark minimal background, 3D-coordinate perspective projection for joint chains, point clouds and networks, with explicit point-to-point transformations. These are explanatory illustrations, not robot meshes or physics simulations. Inter-scene visual continuity is requested in the storyboard, not guaranteed by the engine.
- Quantitative result cards require a contiguous quote in extracted PDF/abstract text and matching numeric strings; this is a conservative textual check, not a semantic audit of labels/conditions. No metric card if verification fails.
- Keeps Korean narration, existing audio reuse, title, scrubber, filters, scheduled jobs and no paid API requirement. v10 MP4 path supported by new IPA. Existing movies kept until replacement succeeds.

## Install
```bash
cd ~/Downloads/RoboBrief
git pull --rebase origin main
unzip -o ~/Downloads/RoboBrief_v0.10_Update.zip
git add -A
git commit -m "v0.10 Reference-driven editorial modes"
git pull --rebase origin main
git push origin main
```
Install the new IPA from Build iPhone IPA; run Daily robotics feed once. Existing visual plans are revised and videos rebuilt subject to free quota and workflow deadlines.

## Validation
12 animation/editorial/story tests and 3 voice routing tests passed; Python compile and Swift syntax parsing passed. Full shorts regression exceeded a local 28 s timeout while rebuilding the test movie (first export succeeded). Real Gemini planning, Supertonic runtime, Xcode type checking and device streaming not verified. The supplied screen recordings were used only as references, not distributed or embedded.
