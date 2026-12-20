# RoboBrief v0.11 — Blender 3D scientific illustration

Unzip this cumulative update into the existing RoboBrief repository, commit, push, install the new IPA and dispatch Daily robotics feed once. No new API credentials or paid APIs. Existing feed, video assets and bookmarks are not included in the update archive and are not reset.

## Changes
- Gemini storyboard includes bounded 3D objects, paths, camera angles, and motion keyframes. The 2D storyboard and validated spatial scenes are retained as fallbacks. No model-generated Python, downloaded arbitrary mesh, or executable asset.
- Blender 4.x headless Cycles CPU worker creates actual 3D meshes, articulated generic serial-arm hierarchy, joints, trajectories, network and point-cloud geometry, surface materials, lighting and camera motion. The generic arm is not a specific manufacturer's URDF; all generated scenes are explanatory, not measured or physically simulated.
- 480×408 panel, up to 96 samples of time per scene at 12 fps (long scenes are resampled), 8 Cycles samples with denoising, 4 CPU threads maximum, 150s worker timeout. MP4 remains 540×960/24 fps for existing native overlay. Longer cuts may show repeated adjacent frames. No full scene is looped.
- Multiple original research-video clips, exact figures and source-verified metric cards remain; protected method scenes are not covered by original-video inserts. Source videos remain streamed by the app, not copied into Pages. Old narration reused when upgrading video visuals.
- 3D counts and fallback counts are recorded in analysis.renderStats. Two attempts at 3D rendering before settling on fallback if unavailable. Existing videos are replaced only after a new MP4 is completed. Deadline guard reserves time for saving and deployment.
- GitHub Actions installs Blender and runs a real 3-frame CPU smoke test. See `Test actual Blender CPU rendering` and `3D render summary` in logs. Install/test failures are non-fatal to keep the pipeline operating.

## Local verification
Python syntax, Swift parse (not iOS compile), YAML parse, 3D schema validation, subprocess contract, fake image sequence compositing with actual FFmpeg, editorial, voice and prior tests. Blender executable absent and external package download unavailable in the authoring environment; actual Cycles rendering and Gemini storyboard output have NOT been verified. Smoke test is configured in CI, not yet executed there. No claim of matching reference reel quality. CPU performance must be measured on runner.
