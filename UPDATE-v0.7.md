# RoboBrief v0.7

Update on top of v0.6. The ZIP also contains v0.6's changed files for users updating from v0.5.2. Do not replace the repository or existing feed. Extract over the repo root, commit and push. Wait for Build iPhone IPA, install the new IPA, then run Daily robotics feed. Version 0.6 cannot play the new v7 MP4 path. No new API key or billing setting required.

## Changes
- A separate Gemini storyboard request reads the PDF (or abstract if unavailable) and existing narration. It returns bounded JSON geometry and normalized keyframes, not executable Python. Existing narration is unchanged. No new paid API or Manim dependency: Pillow renders vector primitives, FFmpeg creates MP4.
- Supports arbitrary polygons, polylines, vectors, ellipses, rectangles, text, translation, scaling, path reveal and timed appearances. All output is labelled conceptual, not real experiment data. Geometry and motion are bounded and validated. This does not certify scientific correctness.
- Each cut chooses mechanism animation or actual research reference. App streams the original direct media for designated research cuts and renders exact cited figure regions locally; no unauthorized rehosting. If timestamp unavailable, one research cut may display an explicitly labelled separate reference clip. No arbitrary fallback figure on v7 cuts. Original YouTube link remains available via details.
- v5/v6 MP4 audio reused if available, without regenerating narration. After successful v7 creation, legacy file is deleted. Existing feed, bookmarks, title, seek bar and Supertonic/Gemini audio route preserved. v4 audio is not automatically reused.
- Invalid storyboard or API quota leaves the paper queued, preserving any existing published movie. Valid plan is cached in feed before render. Daily schedule unchanged. 800 MB published video limit retained.
- New version requires one extra Gemini analysis request per paper, including existing papers. Completion depends on actual free quotas and runtime. No promise of same-day processing.

## Tests
15 Python tests pass including FFmpeg H.264/AAC rendering, moving and distinct geometry, validation, cloud fallback mocked, and old voice extraction. Swift syntax parsed; no Xcode/iPhone runtime or actual Gemini/Supertonic call verified in this environment. Preview is manually constructed test geometry, not Gemini output or scientific results.
