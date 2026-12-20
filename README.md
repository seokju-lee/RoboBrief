# RoboBrief

**Daily robotics research, in short-form video briefings.**

RoboBrief is a native iOS application that turns newly released robotics papers from arXiv into Korean-language research briefings. It combines paper analysis, original project videos, narrated explanations, and interactive subtitles in a vertically scrolling feed.

The project is designed for personal use on iPhone 17 and iPhone 17 Pro, with an emphasis on zero-cost operation using the Gemini API Free Tier, GitHub Actions, GitHub Pages, and SideStore.

## Features

- **Daily paper discovery:** Automatically collects new papers and cross-listings from arXiv `cs.RO`.
- **AI-assisted analysis:** Summarizes research motivation, methodology, contributions, experimental evidence, and limitations in Korean using Gemini.
- **Original research videos:** Discovers publicly accessible project videos and YouTube links from paper abstracts, PDFs, and project pages.
- **On-device narration:** Generates Korean speech using Apple's native `AVSpeechSynthesizer`, without a paid speech API.
- **Short-form experience:** Vertical paging, animated captions, native playback, Liquid Glass controls, SF Symbols, haptic feedback, and Reduce Motion support.
- **Custom research filters:** User-defined Korean and English keywords, AND/OR matching, and an optional video-only filter.
- **Personal library:** Bookmarks, paper search, and cached text for offline reading.
- **Direct source access:** Links to the original arXiv paper, project page, and available media.

## System Architecture

```mermaid
flowchart TD
    A[arXiv cs.RO RSS] --> B[Python ingestion pipeline]
    B --> C[PDF and project media discovery]
    C --> D[Gemini API Free Tier]
    D --> E[Structured JSON feed]
    E --> F[GitHub Pages]
    F --> G[SwiftUI iOS app]
    H[Original project video URLs] --> G
    G --> I[Native playback and Korean narration]
```

## Requirements

- iPhone running iOS 26 or later
- A GitHub account and a public repository
- A Gemini API key from a Free Tier project
- SideStore configured on the iPhone

Xcode is not required on your local computer when building through GitHub Actions.

## Getting Started

### 1. Upload the source code

Create an empty **public** repository on GitHub. Extract the project archive and open a terminal in the `RoboBrief` directory. The repository root must contain `project.yml`, `Sources/`, `backend/`, `docs/`, and `.github/`.

```bash
cd RoboBrief
git init -b main
git add .
git commit -m "Initial RoboBrief"
git remote add origin https://github.com/seokju-lee/RoboBrief.git
git push -u origin main
```

If you are deploying a fork under another account, replace the repository URL with your own.

The workflows are configured not to run in private repositories to avoid potential charges for private-repository runner usage.

### 2. Configure the Gemini API

1. Create an API key in [Google AI Studio](https://aistudio.google.com/api-keys) using a Free Tier project. Do not enable paid billing if you require zero-cost operation.
2. Open the repository's **Settings > Secrets and variables > Actions**.
3. Select **New repository secret** and configure the following:

| Name | Value |
| --- | --- |
| `GEMINI_API_KEY` | Your Gemini API key |

Never commit your API key to the source code or include it in the iOS application.

Optional repository variables can be configured under the **Variables** tab:

| Variable | Default | Description |
| --- | --- | --- |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model used for paper analysis |
| `MAX_AI_CALLS` | `12` | Maximum AI request attempts per workflow run |

Check your project's [active rate limits](https://aistudio.google.com/rate-limit) before changing these values. Model availability and free quotas may change. Without an API key, the pipeline can still collect paper metadata.

### 3. Enable GitHub Pages

Open **Settings > Pages > Build and deployment** and set **Source** to **GitHub Actions**.

### 4. Generate the research feed

Open **Actions > Daily robotics feed > Run workflow**.

The workflow collects new papers, discovers project media, generates Korean research summaries, updates `docs/feed.json`, and deploys the static feed to GitHub Pages.

If repository or organization policies restrict the required `contents: write` permission, review the settings under **Settings > Actions > General**.

For this repository, the feed URL is:

```text
https://seokju-lee.github.io/RoboBrief/feed.json
```

### 5. Build the iOS application

Open **Actions > Build iPhone IPA > Run workflow**.

After a successful build:

1. Open the completed workflow run.
2. Download the `RoboBrief-IPA` artifact.
3. Extract the artifact to obtain `RoboBrief.ipa`.

The workflow also builds the application automatically when relevant source files change. The source archive does not contain a prebuilt IPA.

### 6. Install with SideStore

1. Enable the VPN connection required by your SideStore setup.
2. Open SideStore and navigate to **My Apps**.
3. Tap **+** and select `RoboBrief.ipa`.
4. Complete the installation and open RoboBrief.

Free Apple account signing limits and the seven-day refresh requirement still apply. See the [SideStore FAQ](https://docs.sidestore.io/docs/faq).

The application uses the feed URL derived from the repository at build time. If necessary, enter your GitHub Pages feed URL in the application settings and refresh the feed manually.

## Custom Research Filters

RoboBrief v0.2 lets users define their own research interests without changing the source code.

- Add or remove Korean or English keywords in **My Filter** on the home screen or in Settings.
- Enter multiple keywords separated by commas.
- Select **OR** to match any keyword or **AND** to require every keyword.
- Enable **Video only** to display papers with discovered media.
- Switch to **All** to temporarily disable filtering without deleting saved keywords.
- Reset the filter to clear all keywords and conditions.

Filters are stored locally and are disabled by default. Matching uses text search rather than semantic similarity. The custom filter applies to papers with available briefings in the app; it does not change server-side paper collection or Gemini processing order. Search and bookmarks can still access the full available list.

## Daily Update Pipeline

The ingestion workflow is scheduled for **11:15 AM KST every day**. arXiv may not release new papers on weekends or holidays, and GitHub Actions scheduled runs may be delayed.

The pipeline:

1. Collects the latest `cs.RO` RSS entries, deduplicates by arXiv ID, includes new papers and cross-listings, and excludes replacements by default.
2. Searches arXiv abstract pages and the first four PDF pages for candidate project links.
3. Inspects candidate project HTML for public MP4, MOV, HLS, and YouTube links.
4. Sends the paper PDF and discovered public YouTube or MP4 URL to Gemini for structured Korean explanations, supporting evidence, limitations, and suggested video timestamps. If the PDF is unavailable or exceeds 30 MB, it uses the abstract instead.
5. Retries failed media analysis without video input on a later run. Timestamps are not displayed when no video input is provided.
6. Updates the static JSON feed and publishes it to GitHub Pages.

The application automatically loads the latest feed and caches data for offline text access. New papers do not require an IPA reinstall.

### Quota Handling

When Gemini returns a quota or access error (`429`, `403`, or `402`), the pipeline stops issuing new requests and preserves pending papers for subsequent runs. It does not automatically switch to a paid tier.

The default limit of 12 is the number of request attempts, not a guaranteed number of successfully analyzed papers. A backlog may develop when the number of incoming papers exceeds available quota. Repeatedly failing papers are deprioritized. If RSS collection fails, the next scheduled run reads the latest RSS feed; automatic historical backfilling is not implemented.

## Video Playback and Narration

RoboBrief presents research media through the original source instead of generating synthetic robot footage or hosting copies of third-party videos.

| Media type | Playback behavior |
| --- | --- |
| Direct project video | Streams the original URL through AVPlayer. Original audio is temporarily muted during Korean narration, and playback attempts to seek to available timestamps. |
| YouTube | Uses the official embedded player through WKWebView and `player.html` hosted on GitHub Pages. Branding, controls, and original audio remain unchanged. Korean narration is available in a separate mode. |
| No available video | Presents the briefing using typography and animated information panels. |

For YouTube videos, users can reopen the official player at a suggested timestamp. Restricted or non-embeddable videos can be opened at their original source.

Public availability does not automatically grant permission to download, redistribute, or re-edit a video. RoboBrief does not archive or redistribute the original video files. Generated timestamps are suggestions, not verified frame-level synchronization.

## Technology Stack

| Component | Technology |
| --- | --- |
| iOS application | SwiftUI, iOS 26 |
| Video playback | AVKit, AVPlayer, WebKit |
| Speech synthesis | AVSpeechSynthesizer |
| Research data | arXiv RSS |
| Paper and media extraction | Python, PyMuPDF, HTML parsing |
| AI analysis | Gemini API |
| Feed hosting | GitHub Pages |
| Automation and CI | GitHub Actions |
| iOS project generation | XcodeGen |
| Installation | SideStore |

## Cost and Privacy

The project targets zero recurring cost by using the Gemini API Free Tier, public GitHub repositories with standard hosted runners, GitHub Pages, native iOS speech synthesis, and SideStore. GitHub Actions artifacts are retained for 14 days.

Zero-cost operation is conditional on the applicable provider policies and quotas. Model availability, free usage limits, and preview features such as YouTube URL input may change. No paid Apple Developer Program membership is required for the SideStore workflow, but free account signing restrictions apply (typically up to three active sideloaded apps, including SideStore).

Generated summaries and metadata are published to a public feed. Gemini Free Tier inputs and outputs may be used for product improvement. Use public research materials only; do not submit unpublished or confidential research. The Gemini API key remains in GitHub Actions Secrets and is not embedded in the app.

## Current Limitations

- Project discovery is heuristic and can select incorrect links. Dynamically rendered pages, inaccessible sites, some video formats, and projects requiring external search may not be supported.
- AI-generated explanations, numerical claims, and timestamps are not independently verified. Consult the original paper before relying on them for research decisions.
- YouTube narration is separate from the official video player; it is not a replacement audio track.
- The application does not export rendered MP4 shorts or automatically extract paper figures in this version.
- Live Gemini requests, GitHub Actions deployment, Xcode compilation, and physical iPhone testing were not verified in the original source preparation environment. The first CI run may require adjustments.

## Development and Testing

Run the backend tests from the repository root:

```bash
python -m pip install -r backend/requirements.txt
python -m unittest discover -s tests -v
python -m py_compile backend/update.py
```

Tests cover RSS parsing, YouTube URL identification, project media discovery, mocked Gemini inputs and responses, quota handling, and URL validation. These tests do not substitute for live integration or device testing.

## References

- [arXiv Robotics RSS](https://rss.arxiv.org/rss/cs.RO)
- [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)
- [Gemini API rate limits](https://ai.google.dev/gemini-api/docs/rate-limits)
- [Gemini video understanding](https://ai.google.dev/gemini-api/docs/video-understanding)
- [YouTube developer policies](https://developers.google.com/youtube/terms/developer-policies)
- [GitHub Actions billing](https://docs.github.com/en/actions/concepts/billing-and-usage)
- [Apple Liquid Glass](https://developer.apple.com/documentation/swiftui/applying-liquid-glass-to-custom-views)
