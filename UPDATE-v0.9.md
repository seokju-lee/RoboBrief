# RoboBrief v0.9 — source-aware multi-clip editing

Apply over v0.8. Includes backend, Swift app, project and workflow files. Does not overwrite docs/feed.json, existing MP4s, API secrets or bookmarks. Build a new IPA and run Daily robotics feed once.

- Discover and deduplicate up to 30 direct/YouTube sources from a project page. Keep the original source links in the paper details. Revisit previously discovered single-source projects.
- Sample up to 8 distinct direct MP4/M4V/MOV candidates, at up to 3 time windows each. Source files are temporary; at most 32 MB each. Gemini sees frame pairs and contextual captions plus the narration and chooses relevant source windows. This is sampled visual evidence, not full-frame semantic verification or a reproduction of real experiments.
- Validate requested inserts (source URL and duration grounded in samples, 2–5 seconds requested, clamp to scene duration, no overlapping source ranges or repeated window, at least one method scene without footage). Generate actual time map using the existing narration cut timings. Project footage is streamed directly and muted, not republished in the GitHub Pages MP4. Native player preloads the next insert when possible and does not loop the source. Animation/figure remains available if stream is unavailable.
- Existing v8 narration is reused. A v9 paper with no sampled direct source can retain its generated animation and retry planning later, rather than repeatedly re-encode. Original YouTube sources are links; not downloaded or overlaid.
- Retain existing local neural speech fallback, figures, and paper-specific animation renderer. Daily schedule unchanged.

Validation: new editorial tests use actual synthetic MP4 frame sampling, mocked Gemini JSON, multi-source discovery, non-repetition and method preservation; existing voice router tests and Swift syntax/Python compile pass. Full rendering regression run interrupted by execution limit; iOS SDK build, live Gemini and source network playback not tested here. Instagram reference account was not accessible for playback; no claim of matching its actual editing.
