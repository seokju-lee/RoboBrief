# RoboBrief v0.5.2 — backend TTS efficiency patch

Apply on top of v0.5.1. The patch replaces only the backend and its corresponding TTS tests; it does not overwrite docs/feed.json, videos, or iOS sources.

- Generate one continuous Korean narration per paper, instead of one request per scene.
- Verify the full narration and permit at most one full regeneration for pronunciation/wording mismatches. Optional verification failure does not block publication.
- Estimate scene boundaries by script length and nearby silent intervals, and retain the continuous original audio as the MP4 soundtrack. Alignment remains approximate.
- Space TTS requests by at least 6.5 seconds per model within a workflow run. For transient 429/5xx or transport failures, try the other configured Gemini 3.8 Flash TTS variant, respecting cooldowns. If both are unavailable, preserve the backlog. Authentication/billing errors stop rather than switching to a paid service.
- Log structured API error details with the supplied API key redacted. Request budgets count each actual generation attempt, including fallback.
- Keep existing published videos and the existing automatic workflow schedule.

## Validation

15 local Python tests passed, including simulated HTTP 429 fallback, optional verification failure, and real FFmpeg MP4 creation from mock audio. Actual Gemini API calls require the user's credentials and are not locally verified. Free availability and quotas remain provider-controlled.
