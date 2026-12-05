# Milestone evidence

## Update — 30 November 2026

The phase table below is the 25 November state on the original machine, kept as history. On the second machine, smoke gates now have evidence: `speechlab/data` rewritten (decision 14); Kaldi compiled (decision 15); DAE, speaker model and Kaldi tri1 ASR trained; `scripts.validate_models` passed and wrote `artifacts/smoke/validated.json`; the real-model integration test passed; E0, E1, E3 and E5 ran with 0 failures. That covers the smoke gates of P2–P5 and P7. P6 still lacks a microphone conversation with the trained models. Final profile, MUSAN, E2, E4, E6, E8 and the extensions are not done. Commands, run ids and numbers are in VERIFICATION.md under the 30 November sections.

## Resumed work — 25 November 2026

Full tests now pass in both environments: **40 passed, 1 real-model integration skip** (22.75 s using Linux-native packages; 181.95 s using the original environment). Generated-noise v2 and the full speech split audit pass. Ten actual licensed conversations exist in each split. LAPACKE development files were installed after the restarted Kaldi compiler exposed that dependency. The staged smoke build/training command is running; no trained model or completed speech integration is claimed yet. The older failures below describe the pre-fix state.

This checklist distinguishes implemented source from satisfied exit gates. Update only from actual logs/artifacts.

**25 November update: NOT COMPLETE.** Initial 31 unit tests passed; latest focused API/storage checks have 7 passes and 1 failure. Generated-noise preparation failed the split-leakage audit, and Kaldi setup stopped after OpenFst. Mini speech and small language resources are downloaded, but no trained bundles or real speech end-to-end result exist. Further dependency installation was blocked by an account usage-limit failure in automatic approval review. See VERIFICATION.md for exact evidence.

| Phase | Source work | Exit gate evidence/status |
|---|---|---|
| P0 | Repository, validated YAML, health command, isolated Python environment, exact dependencies, Kaldi pin/setup | Python/scientific dependencies installed. Kaldi build attempted; final readiness must be checked from build log. |
| P1 | Resumable official downloads, safe extraction, manifests/split audit, synthetic conversations, DSP/PCM/information routines | Initial DSP/unit run: 31 passed. Corpus download/preparation counts and completed MUSAN audit are still required. |
| P2 | Monophone/tri1 recipe, graph bundling, real Kaldi decoder adapter | No trained acoustic bundle or held-out decoded utterance has yet been verified. |
| P3 | CDAE architecture, masked Adam training/resume, exact-length inference | Real gradient/one-batch sanity tests passed. Licensed-corpus training, validation SNR/loss curves and checkpoint integration remain. |
| P4 | WebRTC VAD, speaker TDNN/Adam training, unseen-speaker trials, clustering/turns | Shape/norm/gradient/clustering/silence unit tests passed. Real speaker training and DER/count evaluation remain. |
| P5 | Three-branch pipeline, typed failures, immutable JSON/TXT/RTTM/CSV, scoring | Real model end-to-end gate remains. Missing artifacts must remain explicit. |
| P6 | API, persistent worker, recorder/upload page, correction/consent/deletion | API/browser checks under validation. A real microphone conversation with trained models remains required. |
| P7 | Benchmark runner and measured-data report functions | No final profile or speech experiment is claimed. Complete smoke first; AMI/stress/full report coverage still requires work. |
| P8 | Educational GMM likelihood and Viterbi | Optional neural VAD/LLM/channel coding deferred. |

See VERIFICATION.md for actual commands, errors and final available check output. No acceptance target in the specification is marked as measured performance.
