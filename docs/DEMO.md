# Demonstration and manual browser checks

Serve with `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1` and open localhost. Do not claim a successful real speech demo until models, unseen speech, speaker estimation, transcripts and all branches are actually verified.

* With missing artifacts, inspect health and confirm actionable MODEL_NOT_READY behavior.
* Microphone: allow, deny, absent device, supported-codec selection, actual capture settings; stop/discard/re-record, five-minute bound, release tracks on stop/navigation, no automatic microphone start.
* Upload genuine WAV/FLAC/MP3/M4A/OGG/WebM, preview/discard, corrupt/renamed files, empty/short/long/oversize input; confirm clear error. Replace active recording only after explicit UI confirmation.
* Analyze once; confirm disabled repeated submits, real queued/running stages and finished/partial/failed states. Check branch-specific failure messages and no fabricated transcript.
* With **real** trained bundles, upload a permitted 2–3-speaker English conversation with sequential turns. Compare all branches, count, sorted non-overlapping intervals, empty decoder output behavior, audio seek, active transcript row, actual waveform/timeline and downloads.
* Verify keyboard focus, status announcements, mobile layout and microphone secure context. Render HTML-looking transcript text as literal text.
* No-reference WER/DER/SNR must read N/A. Edit transcript-only and timed references, save revision, verify raw JSON unchanged and supported reference metrics recalculated.
* Opt-in stays unchecked. A correction alone creates no contribution. Explicit permission creates pending review only. Delete job, observe separate contribution retention, then withdraw and verify copied audio removal. Test withdrawal after job deletion.
* Explain channel PCM bitrate and separate ideal AWGN link capacity. Do not equate acoustic noise with bit flips or channel capacity with intelligibility.

Real test fixtures come from downloaded licensed speech; no private `demo.wav` is committed. Use an explicit held-out audio path printed in `data/manifests/smoke/test.jsonl` or a generated conversation clean_path. A generated tone/silence proves only DSP/error handling.
