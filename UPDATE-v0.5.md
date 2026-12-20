# RoboBrief v0.5.1 — seeking, batch production, and narration quality

This is an incremental update for v0.4. It keeps the existing bundle identifier, API secret, research filters, bookmarks, feed and existing videos. Do not replace `docs/feed.json` or `docs/videos` with a starter feed.

## Update (Git Bash)

```bash
cd ~/Downloads/RoboBrief
git pull --rebase origin main
unzip -o ~/Downloads/RoboBrief_v0.5.1_Update.zip
git add Sources/PaperCard.swift Sources/Models.swift Sources/RoboBriefApp.swift backend/update.py backend/short_video.py .github/workflows/daily.yml project.yml tests/test_backend.py tests/test_shorts.py UPDATE-v0.5.md
git commit -m "v0.5.1 Best-effort narration verification"
git pull --rebase origin main
git push origin main
```

Run **Daily robotics feed** once and install the new **Build iPhone IPA** artifact using SideStore. If a daily run is already active, let it finish before updating. Do not force-push. No new secret is required.

## Player and video

A native time slider under the movie shows elapsed time and total duration. Dragging pauses playback temporarily, then seeks to the selected timestamp and restores the previous playing or paused state. Old `-v4.mp4` and new `-v5.mp4` paths are supported. New MP4s contain the original arXiv English title, in every frame, with the same continuous narration and 9:16 composition. The old MP4 remains available until the replacement has been successfully generated and published. Existing v4 videos are queued for regeneration rather than treated as complete v5 videos.

## Automatic production queue

The old `MAX_AI_CALLS`, `MAX_VIDEOS` and `MAX_TTS_CALLS` **GitHub repository variables** no longer control the workflow. Their prior values of 1/1/7 need not be edited. Optional new repository variables `BATCH_AI_LIMIT`, `BATCH_VIDEO_LIMIT`, `BATCH_TTS_LIMIT` can cap work; absent/zero means no count cap. The backend stops starting new analyses after 30 minutes and new movies after 85 minutes, while the workflow has a 120-minute timeout. These are soft start deadlines, not hard cancellation of a task in progress. HTTP 402/403/429 stops the affected processing stage without switching to a paid service. A successful run commits and publishes the current completed output and keeps pending metadata for the next run. The schedule is 05:15, 11:15, 17:15 and 23:15 KST (GitHub scheduled runs may be delayed). Actual throughput is constrained by the project's free quota and network/CPU times. Keep billing disabled. No guarantee all 30 videos complete in one run.

Video hosting stays bounded: published movie files share an 800 MB budget. At the ceiling, the oldest videos are archived and their metadata is retained. Git history will still grow; GitHub Pages is not unlimited free hosting.

## Narration and captions

Gemini is instructed to proofread terminology and avoid confusing spoken abbreviations. Known context-specific text errors such as `안정적 파스` are corrected to `안정적 파지`, without changing the standalone acronym PAS. Short subtitles use the corrected narration. TTS still uses the expressive existing Puck voice. A separate Gemini audio-understanding call receives the generated audio clips, without the reference script, and transcribes them. The pipeline compares the transcripts to the corrected scripts, checking known robotics terms and digits plus normalized text similarity. Mismatching clips are regenerated once where possible. If the mismatch persists, verification is unavailable, or regeneration fails, publish the available valid generated audio with corrected subtitles and log a warning. Initial speech generation and MP4 encoding must still succeed. Optional `GEMINI_VERIFY_MODEL` selects an audio-capable model; the default is the same analysis model. This is a best-effort quality check, not a guarantee of perfect pronunciation, subtitle timing, scientific correctness or error-free transcription. Additional model calls consume free quota. No device TTS fallback is introduced.

## Validation

14 Python unit tests passed, including a real 9-second H.264/AAC MP4 render with synthetic silent test audio, terminology normalization, simulated blind transcription and publication despite persistent speech mismatch or unavailable verification. Swift parser and YAML syntax checks passed. Live Gemini audio generation/transcription and Apple SDK/device compilation and seek behavior are not verified here.
