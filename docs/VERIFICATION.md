# Actual verification record

Date: 24 November 2026 (user timezone America/Bogota).

* Complete 779-line specification read before source creation; both supplied copies have the same size and were preserved.
* Inspected Downloads and applicable ancestor instruction paths; no existing ASR project found.
* Initial CIM/Python/WSL checks inside sandbox failed (access restrictions / inaccessible Windows Python alias). Read-only hardware/WSL checks outside sandbox succeeded. Ubuntu 26.04, 8 logical CPUs, about 7.7 GiB WSL RAM, CPU PyTorch.
* Installed Ubuntu audio/build prerequisites and isolated Python dependencies. Exact environment is captured by `python -m scripts.health > logs/environment.json`; reproducible installed versions are in requirements.lock.
* `python -m pytest -q tests/unit` completed: **31 passed in 196.08 seconds**. This included real Adam updates on generated one-batch DAE/speaker fixtures, not corpus training or ASR quality tests. Raw output: `logs/unit_initial.log`.
* `node --check app/static/app.js` completed with exit 0.
* First Kaldi build failed: sph2pipe 2.5 under GCC 15 C23 default rejected `word_get(fpin)`. Retried using GNU C11. First log: `logs/kaldi_build.log`; retry: `logs/kaldi_build_retry.log`. Do not infer a completed Kaldi build without the final executable checks.
* Expanded tests initially stalled during imports/I/O on WSL's NTFS mount. Process diagnostics showed wait channel `p9_client_rpc`. That attempt was interrupted for a Linux-cache rerun; do not count it as a pass.
* Mini train download is real and resumable. Publisher checksum/extraction completion and counts are recorded only by the download/preparation manifests, not this narrative.

Later checks/results will be appended after their actual completion. Marked integration tests skip explicitly when real bundles or held-out speech are absent. No training WER, DER, speaker count accuracy, SNR improvement or fabricated transcript is reported here.

## Status checked 25 November 2026

### Resumed verification

After fixing hum generation, the generated-noise split audit passes (6 train, 6 dev, 2 test recordings). The previous files remain separate under the original directory; new files use generated_noise_v2. Full speech preparation passed: 1,427 train utterances / 26 speakers, 1,089 dev utterances / 26 different speakers, and 92 test utterances / 2 held-out speakers. Ten actual licensed-speech conversations were generated per split.

The complete test rerun using Linux-native package storage completed: **40 passed, 1 skipped in 22.75 seconds**. The skip is the real-model integration test; trained bundles remain unavailable. The prior API failure is resolved by moving spectrogram rendering out of job completion and into its requested endpoint. No timeout threshold was increased.

Kaldi setup now uses an immutable script snapshot, avoiding read-offset corruption when source files change during a build. The restarted build passed setup/configuration and reached compilation, where `lapacke.h` was missing. LAPACKE is now an explicit setup prerequisite and link dependency. Compilation must still finish before any ASR training claim.

The older failure record below is preserved as history, rather than overwritten as if those attempts succeeded.

The project is NOT complete. Latest focused API/storage run: **7 passed, 1 failed** in 669.68 seconds. The failing test is `test_real_worker_silence_partial_and_reference_privacy`; inspect `logs/tests_api.log`. The previous 31-test unit run remains a separate initial result, not proof that the final source passes the complete suite.

Mini train/dev, vocabulary, lexicon and small trigram resources were downloaded, publisher checksums checked where available, and extracted (`logs/download_native.log`). Generated-noise smoke preparation failed its leakage audit: identical audio SHA-256 `4d6c75e5fcd861e827424927575a0afda0a840c2a6bc41ae1f44204a67e9eb97` occurred in train and dev. Do not use that noise split for training. The deterministic hum generator needs split-safe variation or grouping before preparation is rerun.

The Linux-cache Kaldi build completed OpenFst but stopped with `scripts/setup_kaldi.sh: line 22: ons: command not found`. Restart and verify the setup script before acoustic training. No trained DAE, speaker or ASR bundle exists under artifacts; no successful real-speech integrated run or benchmark is established.

Latest lint log reports 14 files reformatted and one error fixed, with zero remaining in that invocation. This does not establish a complete test pass. The two supplied specification copies and repository copy share SHA-256 `fd4f80cf72459f55ba900132d96c80eacc9504cbb228db879029153e40e6fef0`.

The next native dependency installation was NOT executed: automatic approval review could not complete because the account reached its usage limit. The reviewer explicitly said this was a review failure, not an unsafe-action determination. No attempt was made to bypass that review.

## Documentation check — 28 November 2026

Fresh clone at `4c861fc`, branch `docs/readme-preinforme`, Windows 10 Home host (build 19045; this line first said Windows 11, corrected 29 November) with about 1 GB free memory.

* `speechlab/data/` is absent from Git. `git check-ignore -v speechlab/data/x.py` reports `.gitignore:7:data/`: the unanchored rule meant for the corpus folder also hides this source package. Eighteen tracked Python files import `speechlab.data` (API, pipeline, benchmark, training, scripts, one unit test and the integration test; `git grep -l "speechlab\.data" -- "*.py"`). `python -c "import speechlab.data"` fails with `ModuleNotFoundError`.
* Read-only search for an original copy found nothing: `C:\Users\Asus ROG\Downloads` (depth 4) and WSL `Ubuntu-24.04` under `~`, `/opt`, `/srv` (depth 7) contain no `speechlab/data` directory or `manifests.py`. `~/.cache/speechlab-runtime` does not exist in that WSL. DECISIONS.md describes the original environment as Ubuntu 26.04, so the copy is likely on the machine where the code was written.
* `scripts.health` and the unit tests were NOT run here: the Windows Python 3.14 has no PyTorch, this WSL has no project environment, and memory was critically low. The 40-pass record above remains from the original environment.
* Synthetic DSP controls for the pre-report ran with Windows Python 3.14.3, NumPy 2.5.4, SciPy 1.18.1 (`docs/informe/generar_figuras_preinforme.py`). They call `speechlab.audio` noise, filter, PCM and information functions on generated signals; the realized-SNR error was at most 5.3e-7 dB over 20 target/noise pairs. Values are in `docs/informe/trazabilidad.json`. These are not ASR or diarization results.

## F1 and F2 check — 29 November 2026, evening

* `speechlab/data` rewritten from its consumers' contracts (DECISIONS.md, decision 14); the `.gitignore` rule is now `/data/`. `git check-ignore -v speechlab/data/manifests.py` prints nothing and `git check-ignore -v data/raw/x` prints `.gitignore:7:/data/`.
* WSL Ubuntu 24.04 clone `~/NoiseASR` at `76beb6d`, Python 3.11.18, torch 2.15.0+cpu: `python -m scripts.health` exits 0 and reports every model bundle and the Kaldi binaries as missing; `python -m pytest -q -m 'not integration'` gives **48 passed, 1 deselected in 23.72 s** (the 40 earlier tests plus 8 new ones in `tests/unit/test_data.py`); `ruff check app speechlab scripts experiments tests` passes.
* The Kaldi build was started at the pinned commit `e02e35f0254bb033fab73d1df99fc34123e31d56` (OpenFst 1.8.4 compiling) and stopped on purpose after about 25 minutes to free host memory; `bash scripts/setup_kaldi.sh` resumes it.
* No model has been trained and no WER, DER or speaker-count result exists.

## F4 smoke data and pre-report — 29 November 2026, night

* Smoke data prepared in the WSL clone `~/NoiseASR` at `76beb6d` with `python -m scripts.download_data --profile smoke --datasets librispeech lm`, `python -m scripts.prepare_data --profile smoke --noise-source generated` and `python -m scripts.generate_conversations --profile smoke`. Logs are in `~/NoiseASR/logs/` (not in Git).
* `train-clean-5.tar.gz` (332 954 390 B) and `dev-clean-2.tar.gz` (126 046 265 B) were fetched with curl from www.openslr.org (about 1.15 MB/s; the other mirrors gave 0.07 and 0.5 MB/s) and then passed the publisher MD5 in `scripts.download_data`. The vocabulary, lexicon and `3-gram.pruned.3e-7.arpa.gz` have no publisher checksum; their local SHA-256 is in `data/download_manifest.json`.
* `data/manifests/smoke/audit.json`: train 1427 utterances / 26 speakers / 4.989 h, dev 1089 / 26 / 2.036 h, test 92 / 2 / 0.321 h; noise 6 / 6 / 2 generated files (train and dev hum, pink, white; test impulsive). The cross-split audit over `sha256`, `utt_id`, `speaker_id` and `recording_id` (noise: `sha256`, `noise_id`) passed, with 0 duplicate audio in every split. These counts equal the 25 November record above, although `speechlab/data` was rewritten.
* Ten conversations per split. Test: 1–2 speakers, 3–5 turns, 41.5–59.8 s, SNR 6.5–16.5 dB, impulsive noise. Dev: 1–6 speakers, 3–11 turns, 31.0–65.8 s. Train: 1–6 speakers, 3–6 turns, 44.7–78.2 s. Largest realized-SNR error over the 30 conversations: 4.9e-7 dB. `syn_test_0009` needed a common gain of 0.689 and still met its SNR.
* `docs/informe/generar_figuras_preinforme.py --datos <WSL data/> --commit-datos 76beb6d` ran on Windows Python 3.14.3 at commit `f947b16` and wrote `datos_smoke` to `docs/informe/trazabilidad.json`. The script now records the common gain of the 20 synthetic SNR pairs: it was below 1 in 9 pairs (minimum 0.091). The 28 November pre-report said the gain was 1 in all cases; that sentence was wrong and is corrected in the 29 November version. The realized-SNR error stays at 5.3e-7 dB.
* The test run above is stored in `docs/informe/pruebas.json` for the pre-report. The Word pre-report was rebuilt with the instructor's structure (43 pages, 26 tables, 7 figures, 72 equations; every cross-reference resolved in the second build pass).
* Still no trained model and no WER, DER or speaker-count result. Kaldi and training are scheduled for an unattended night run.

## Night run — 30 November 2026

* `wsl-setup/noche.sh` (outside Git) ran in tmux in the WSL clone `~/NoiseASR` at `76beb6d`, from 00:47 to 02:02. `logs/noche_resumen.txt`: `kaldi_build` exit 2 at 01:16; `dae_train` exit 0 at 01:54; `speaker_train` exit 0 at 02:00; `tune_diarization` exit 0 at 02:01; `validate` exit 1 with `MODEL_NOT_READY`, because the ASR bundle and the Kaldi binaries are missing. No integration test or benchmark ran. `KALDI_BUILD_JOBS` was 2, because `~/noiseasr-env.sh` sets it before `noche.sh` does.
* Kaldi stopped in `src/matrix` (`kaldi-vector.o`, `kaldi-matrix.o`): `too few arguments to function 'void stptri_(...)'` against `/usr/include/lapack.h` from liblapacke-dev 3.12.0. See decision 15.
* DAE (`artifacts/smoke/dae/`, not in Git): 40 epochs, the configured maximum, about 90 s each on CPU. Best validation loss 0.03874 at epoch 36, saved as `inference.pt`. On the 3 fixed dev mixtures at 5 dB that `dae_diagnostics` scores, the mean SNR went from 5.00 to 12.20 dB at that epoch; the saved example `1272-135031-0000` went to 13.27 dB.
* Speaker model (`artifacts/smoke/speaker/`): 13 epochs, stopped by patience. Best dev EER on unseen dev speakers 0.2266 at epoch 7.
* `scripts.tune_diarization` on the 10 dev conversations: chosen threshold 0.60, dev DER 0.341, speaker-count MAE 1.6. The grid is 0.15–0.60 in steps of 0.05, so the chosen value sits at its upper edge.
* Fix check at `7f82b72` (branch `fase-3-kaldi`), 07:20–07:22: `bash scripts/setup_kaldi.sh --configure-only` exit 0; then `make -C src/matrix kaldi-vector.o kaldi-matrix.o` exit 0 (peak 300 MB, 13.6 s). The full Kaldi build, ASR training and benchmarks have not run yet. These are dev-set and training diagnostics, not test results: there is still no WER, DER or speaker count on test.
