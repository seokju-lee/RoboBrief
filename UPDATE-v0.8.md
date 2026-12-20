# RoboBrief v0.8 — Scientific motion design

Update from v0.6 or v0.7 with this archive. This is a source-code overlay; it does not include or overwrite docs/feed.json, existing MP4s or API keys.

- Enhanced vector renderer: perspective backdrop, layered polygon geometry, glass/solid surfaces, soft light bloom, shadow, anti-aliased edges, eased reveals and optional camera pan/zoom and polygon rotation.
- New plans may specify camera/effect/rotation; existing v7 plans render using compatible defaults without another Gemini request. Rotation applies to lines/polygons, not text or axis-aligned rect/ellipse objects.
- Existing v5–v7 audio is reused when available; existing video is retained until new export succeeds. Versioned MP4 URLs avoid stale cache. Source MP4 streaming and PDF research overlays retain v7 cut-based selection.
- No additional paid API or video generation model. This is a 2D vector renderer with depth cues, not 3D physics simulation. The demo is manually specified, synthetic and silent.

Git Bash:
```bash
cd ~/Downloads/RoboBrief
git pull --rebase origin main
unzip -o ~/Downloads/RoboBrief_v0.8_Update.zip
git add -A
git commit -m "v0.8 Upgrade scientific motion graphics"
git pull --rebase origin main
git push origin main
```
Install the new IPA (old apps reject v8 file URLs), then run Daily robotics feed once or allow its scheduled run. No new API variables required.

Verification: 15 existing unit/integration tests passed locally including real FFmpeg encoding and voice reuse; Swift parser check passed. Xcode/iOS playback and live Gemini plans are not tested here.
