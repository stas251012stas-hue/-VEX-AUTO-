# VEX AUTO — Vex_3

An English-only YouTube Shorts pipeline for Vex_3 (@vexorlyn_n). It creates original typography and diagrams, synthesizes narration locally with Piper, and uploads at most one queued Short every 48 hours.

## Included
- A finite, sourced queue of three automotive facts.
- Original 1080×1920 motion cards; no stock footage or copied vehicle images.
- Offline narration with Piper voice en_US-joe-medium.
- A YouTube Data API uploader that verifies the authenticated channel ID.
- A six-hour GitHub Actions schedule, a 48-hour upload guard, and duplicate markers.
- Publishing is OFF by default. It runs only when the repository variable PUBLISH_ENABLED is true and OAuth secrets exist.

The queue stops when empty. New topics and scripts are not generated automatically.

## One-time OAuth setup
1. In Google Cloud, create a project in Personal mode, enable YouTube Data API v3, and create an OAuth Desktop client. Personal mode avoids the seven-day refresh-token expiry for OAuth apps in Testing mode. Use the Google account that owns/manages Vex_3.
2. Save the downloaded client JSON locally at the repository root as client_secret.json. Never commit or send it.
3. On your Windows PC, install Python 3.12+, run pip install -r requirements.txt, then python scripts/authorize_youtube.py. Approve the YouTube upload and read-only scopes on Google's consent screen. The helper saves .secrets/token.json and never prints token values.
4. In that local file, copy client_id, client_secret, and refresh_token to GitHub → repository Settings → Secrets and variables → Actions as repository secrets named YOUTUBE_CLIENT_ID, YOUTUBE_CLIENT_SECRET, and YOUTUBE_REFRESH_TOKEN. Never paste them into chat.
5. Add an Actions repository variable named PUBLISH_ENABLED with value true. Until then the scheduled workflow is skipped. Once enabled, queued videos upload publicly without per-video review. To pause uploads, set it to false.
6. In config/queue.json, privacy_status is public. Change to unlisted or private before enabling if preferred.

Personal-mode OAuth is restricted to the app creator's Google account. A Workspace-managed account may have additional administrator rules. Google currently says public uploads do not require an API compliance audit within the default quota.

## Local run
Install FFmpeg and the Python requirements, download the voice with python -m piper_tts.download_voices en_US-joe-medium, set the three YOUTUBE_* environment variables and PUBLISH_ENABLED=true, then run python src/run.py. The same channel and 48-hour checks apply.

## Safety and licensing
- The uploader fails closed unless OAuth matches channel ID UCnv_iIUyz7EcbL2hzkMnzrw.
- Tokens, OAuth JSON, audio, voice models, and MP4 files are ignored by Git.
- Piper is GPL-3.0-or-later. Joe's voice lists CC0 training data; check the current model card before changing voices.
- Sources are included in the queue and video description.
- A stable [VEXAUTO:<id>] marker plus state/published.json avoids repeat uploads after normal retries.
- GitHub Actions must be enabled; the workflow token needs contents: write to save publication history.

## References
- [YouTube upload guide](https://developers.google.com/youtube/data/guides/uploading_a_video)
- [OAuth scopes](https://developers.google.com/identity/protocols/oauth2/scopes)
- [Piper CLI](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md)
- [Piper voice license guidance](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/COMMERCIAL_USE.md)
- [Joe model card](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/joe/medium/MODEL_CARD)
- [Google OAuth Personal mode](https://support.google.com/cloud/answer/15549945)
- [Audi MediaCenter — 4.0 TFSI](https://uploads.audi-mediacenter.com/system/production/uploaded_files/15938/file/05e3cd3eed820c594bd9c15bbf872bf198bd6fb5/20191114_enAudi_S8_final.pdf)
- [Porsche Newsroom — 911 history](https://newsroom.porsche.com/en/press-kits/911-s-t/60-years-of-the-Porsche-911.html)
- [BMW Group Press — 2025 M3](https://www.press.bmwgroup.com/usa/article/detail/T0442408EN_US/the-new-2025-bmw-m3?language=en_US)
