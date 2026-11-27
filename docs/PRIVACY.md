# Local data lifecycle

The app accepts audio for immediate analysis without training consent. No audio/voice embedding is uploaded to a third-party service. The localhost-only default is for one trusted user; UUIDs do not provide multi-user authentication. Do not expose it remotely without authentication, TLS and an ownership/security review.

Jobs use UUID directories under configured runtime storage. Original audio, canonical PCM16 audio, actual branch artifacts and immutable raw result are retained for 24 hours by default. Cleanup runs at worker startup and periodically; active/queued jobs are not deleted. Explicit deletion rejects a running job and deletes queued/completed job files safely. Startup marks interrupted runs failed/retryable.

Corrections are separate reference revisions. Inference never receives correction transcripts. Metrics calculated against corrections are stored separately; the raw result does not change. Transcript-only references support WER, timed speaker references support DER/count, and neither supplies clean-waveform SNR.

Contribution consent version 1.0 states: “I have permission from all recorded speakers and agree to contribute this recording and my corrections to the local research dataset.” The checkbox starts unchecked. Record consent time, version, random ID, reference revision, scope and audio hash. Pending audio is a separate copy; an offline human reviewer must approve it. No upload triggers retraining. No names or demographics are requested.

Deleting the original job does not silently withdraw a separately consented contribution. Withdrawal removes its audio, reference manifest and approved-pointer artifact, and retains a minimal consent-withdrawal record. Already trained checkpoints may need retraining to remove influence; exact unlearning is not promised. Future training-manifest tooling must recheck active approval/consent before each run.

Audio, embeddings, correction text, checkpoints and datasets are excluded from Git and application diagnostics. Worker error logs contain job UUID and exception class, not transcripts. Use local storage with appropriate OS permissions; no telemetry or cloud synchronization is configured.
