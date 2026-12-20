# RoboBrief 0.6 — Original research playback and local neural narration

Install this update over v0.5.2 in the existing repository. It deliberately excludes `docs/feed.json`, previously generated videos, API secrets, media permission manifests, and user settings. A new iOS build is required to enable the source playback overlay and v6 movie URLs.

- The original project MP4/HLS stream (when discovered and playable) takes priority in the research visual area; the generated short's narration, subtitles, and title remain. Verified scene timestamps are used when available; otherwise the original is labeled reference footage, not synchronized evidence. No third-party footage is republished by default. YouTube remains available via the original official player/link; no downloading or editing YouTube videos.
- If the stream is missing/unplayable, the iPhone fetches the original PDF and crops detected Figure/Table coordinates for display, without publishing a copy to GitHub Pages. Crops may be unavailable or imperfect; generated paper-specific diagrams are the last fallback. Concept graphics are not experimental footage or measured results. Source availability and rights may constrain playback.
- New videos preserve exact render-cut start times; v5 videos use approximate narration-based timing. Existing v5 audio tracks are reused when re-rendering their existing scripts. A successful new movie replaces the old only after rendering finishes. The audio cache stores exact script/style-keyed WAV files in the Actions cache (bounded to 300 MB).
- Gemini Flash/Flash Lite TTS are preferred; on quota/billing/transport error the runner uses Supertonic 3 locally on CPU. No paid API or paid service is needed for local speech. `VOICE_MODE=local` skips cloud TTS entirely; `SUPERTONIC_VOICE=M4` (default) may be changed to M1–M5 or F1–F5. The local model and SDK use the pinned official public archive; first use downloads model weights. Model cache and speech cache are separate from the published site. Supertonic model license: see the upstream LICENSE in the pinned snapshot. SDK: https://github.com/supertone-oss-archive/supertonic-py ; model: https://huggingface.co/supertone-oss-archive/supertonic-3 . Voice quality differs by model; pronunciation and audio verification are best effort, not guarantees.
- The four daily schedules and existing BATCH_* controls are preserved. Previously completed v5 videos are regenerated after unpublished videos, subject to runtime and storage constraints. A failed original source falls back to figures or concept graphics. A local model download/install failure leaves pending work for a later run.

## Update (Git Bash)

```bash
cd ~/Downloads/RoboBrief
git pull --rebase origin main
unzip -o ~/Downloads/RoboBrief_v0.6_Update.zip
git add -A
git commit -m "v0.6 Prioritize research media and local neural narration"
git pull --rebase origin main
git push origin main
```

Run Daily robotics feed once for validation. Build iPhone IPA is triggered by the Swift source update. Install the newly built IPA via SideStore. Afterwards the scheduled workflow updates the feed without reinstalling the app. No new API key is required. Keep the Gemini project on Free Tier.

## Verification

Python unit tests, including mocked cloud-to-local fallback/cache, real FFmpeg MP4 render and legacy voice reuse, plus Swift syntax parse and YAML parse. Actual Supertonic model download/inference, real Gemini requests, iOS SDK compilation, source streaming and PDF crop behavior on device remain unverified in the build environment. No guarantee that every paper produces a usable original source or that all pending papers finish in one run.
