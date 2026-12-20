# RoboBrief v0.4 — rendered vertical video

The home feed now plays finished H.264/AAC MP4 files (540 × 960, 24 fps), rather than reading segmented text on the phone. Playback automatically starts on the visible card; tap to pause, swipe to move. Bookmarks and filter preferences remain local and the bundle identifier is unchanged. Older analyses without a video are retained in Explore, but not displayed in the video feed.

## Update (Git Bash)

From the existing repository, synchronize first, then extract the update archive directly into the root. Commit the changed source files, rebase any new feed commits, and push. Do not force-push. Rebuild and install the new IPA with SideStore. A successful Daily robotics feed run must publish at least one video to `docs/videos` before it is visible in the new app.

## First production run

Keep the Gemini project on the Free Tier. Set the existing `GEMINI_API_KEY` secret to its key. In Actions variables set `MAX_AI_CALLS=1`, `MAX_VIDEOS=1`, `MAX_TTS_CALLS=7`. The default TTS model is `gemini-3.8-flash-tts`, default voice `Puck`; optional `GEMINI_VOICE` changes the voice. Once verified, raise both analysis and speech request budgets as appropriate for your actual free quota. Each movie requires 3–7 expressive speech requests; requests are not automatically routed to paid service. This code does not itself verify billing status. There is no device TTS fallback; failed voice requests leave the movie pending. Captions are approximated within each scene based on text length, while scene boundaries use actual audio duration.

## Visual media and rights

No whole-paper screenshots. Relevant actual graphic regions near matching figure/table captions are cropped only when paper redistribution rights are identified (CC BY or CC0). These are heuristic crops, not guaranteed figure segmentation. When no reusable graphic/footage is found, original explanatory motion graphics depict contact, locomotion, perception or data flow; they are explicitly labeled as illustrations, not experimental evidence. They are template-driven 2D animations, not photorealistic generative footage. A project MP4 can be incorporated only with explicit reuse permission. To enable an authorized video, populate `backend/media_permissions.json` with the paper ID, exact source URL, `reuseGranted: true`, and credit, e.g.:

```json
{"2612.12345":{"url":"https://example.org/demo.mp4","reuseGranted":true,"credit":"Author or lab, license / permission"}}
```

Only set `reuseGranted` when permission actually exists. YouTube remains a source link in the paper details; it is not downloaded or edited. Existing videos are capped at 30 published files, 20 MB maximum each. Git history can grow over time; this is not unlimited free video hosting. A video eviction retains the paper metadata. Rendering and publishing can take multiple minutes. The existing daily workflow and build workflow remain the deployment mechanism.

## Validation

Python unit tests cover arXiv parsing, media discovery, mocked Gemini analysis and speech, rejecting full-page fallback, and rendering a 9-second three-scene test MP4 with synthetic silent test audio, checked using ffprobe. Swift parse checked, but Apple SDK compilation, iPhone playback, actual Gemini audio response and listening quality need live CI/device verification. No real human recording or paid generative video API included.
