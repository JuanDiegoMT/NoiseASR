# SpeechLab

Use [the project specification](NOISE_ROBUST_ASR_PROJECT_SPEC.md) as technical requirements. Preserve user files. Never manufacture data, training success, transcripts, or metrics. Adam is required for new neural models; Kaldi GMM training uses statistical re-estimation. Start with smoke; do not scale before smoke gates pass. Record decisions and actual checks in docs. Keep audio, checkpoints and generated results out of Git. No external audio services. Run tests appropriate to each change.
