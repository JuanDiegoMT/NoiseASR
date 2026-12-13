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

## Day run — 30 November 2026

Runs on the WSL clone `~/NoiseASR`; logs, `artifacts/` and `results/` stay outside Git.

* Kaldi: `bash scripts/setup_kaldi.sh` at `5707075` finished in 43 min with 2 jobs (07:31–08:14, `logs/dia_kaldi_build.log`). `gmm-latgen-faster`, `compute-mfcc-feats`, `lattice-best-path` and `arpa2fst` exist (checked again at 22:05).
* ASR, first try: `scripts/train_asr.sh` stopped after 20 s; `utils/prepare_lang.sh` found no `fstcompile` (decision 16a, fixed in `065df18`). Second try (11:21–12:15): MFCC, monophone, tri1 with 2000 leaves and 10 000 Gaussians, graph and dev decoding all finished. Then `scripts/bundle_asr.py` failed on the relative path `artifacts/kaldi_version.txt`, because `train_asr.sh` runs it from `runtime/kaldi/smoke` (fixed in `95c791f`). Only the bundle step was rerun; decoding was not repeated.
* ASR on dev-clean-2, reference segmentation: WER 30.66 % [6174 / 20138, 684 ins, 785 del, 4705 sub] with LM weight 10 and penalty 0, the settings the pipeline uses. The best of the 33 scored combinations is 28.29 % (`wer_13_0.0`); it was not adopted.
* `python -m scripts.validate_models --profile smoke` exit 0 (12:18–12:19) on `syn_test_0000`; it wrote `artifacts/smoke/validated.json`. `python -m pytest -q -p no:cacheprovider -m integration`: 1 passed, 51 deselected in 47.27 s. `python -m scripts.health` exit 0, with dae, speaker and asr ready and the optional LLM disabled. `ruff check scripts/bundle_asr.py` passes.
* Benchmark at `95c791f`, one BLAS/OpenMP thread per lane (`wsl-setup/tarde.sh`, outside Git):
  * E0 pilot, 1 recording: `results/20261130_122027_842fdb`, 6 rows, 0 failures.
  * E0 + E5: `results/20261130_122149_912f0a`, 10 recordings, 60 rows, 0 failures, 15 min. WER with predicted turns: raw 20.6 %, classical 29.8 %, DAE 22.2 % (1379 reference words); with oracle turns 19.7 %, 32.8 %, 21.4 %. DER with predicted turns 24.6 %, 24.1 %, 21.0 %. Paired raw − DAE WER difference −1.6 points, 95 % interval [−4.7, 1.3] over 10 pairs and 1000 replicates: not conclusive.
  * E1: `results/20261130_122149_61a8ac`, 3 recordings × 21 conditions, predicted turns only, 189 rows, 0 failures, about 2 h. Summed WER: raw 64.2 %, classical 69.2 %, DAE 58.8 %.
  * E3: `results/20261130_123646_d1185f`, 3 recordings × 18 conditions, predicted turns only, 162 rows, 0 failures, 2 h 09 min. Without noise, raw WER 19.3 % at 16 kHz/16 bit, 55.1 % at 8 kHz/8 bit and 95.0 % at 4 kHz/4 bit.
* Long input: the first 290 s of the 10 noisy test conversations, joined in manifest order (`runtime/largo/largo_290s.wav`), went through `python -m scripts.run_demo` with all three branches. It completed in 975 s with no `PROCESS_TIMEOUT` under the new decode limit (decision 16b); RTF 1.15 raw, 1.27 classical, 0.92 DAE. Every branch counted 1 speaker, but those 290 s hold 2 reference speakers (`librispeech:1970` and `librispeech:3947`). The file has no reference transcript, so no WER or DER was scored.
* The automatic monitor loop stopped by itself at 16:07 after consecutive failed wakes, so the report was rebuilt at 22:20: figures and `docs/informe/trazabilidad.json` at `a73aa3b`, and the Word in `1782c63` (54 pages as PDF; the PDF stays outside Git), with every cross-reference resolved. The figure script fix in `a73aa3b` reads the relative `result.json` path that `run_demo` prints.
* Not done: microphone demo with the trained models, presentation or video, merge to `main` (0 pull requests on GitHub at 22:04), E1 and E3 with 10 recordings or oracle turns, MUSAN, final profile, E2, E4, E6, E8.

## Merge, backup and final report — 5 December 2026

* PR #1 (`fase-6-experimentos` → `main`) was merged on GitHub at 18:15 UTC: `main` is `66cb629` and contains `9aceabb`. GitHub deleted the three phase branches. The Windows clone and the WSL clone `~/NoiseASR` are on `main` at `66cb629`.
* Backup outside Git, in the folder `NoiseASR_respaldo_smoke` next to the repository (`wsl-setup/respaldo.sh`): `modelos_smoke.tar` (525 414 400 B, all of `artifacts/smoke`; the copied files hash the same as the originals) and `resultados_smoke.tar.gz` (5 011 689 B, 231 files: `results/` without audio, `logs/`, `data/manifests/smoke/`, the dev scoring of the ASR and the `result.json` of the 290 s input), with `SHA256SUMS.txt` and `LEEME.md`. Kaldi binaries and the corpus are not in it; they are rebuilt with `scripts/setup_kaldi.sh` and `scripts.download_data`.
* Final report on branch `fase-7-entrega`: `docs/Informe_Proyecto_Final_NoiseASR.docx` (55 pages as PDF, 11 figures, 29 tables, every cross-reference resolved). New in it: cover «Informe final»; figure 10, E3 WER against PCM rate; figure 11, speaker-count matrix of E0 and mean RTF per branch; 95 % bootstrap bands in figure 9 (3 recordings per condition, 1000 replicates, seed 42); long tables no longer leave a caption alone on a page. No new measurement was run: every number comes from the 30 November runs listed above.
* Reading the existing rows: in E0 the speaker count was exact in 4 (raw), 5 (classical) and 9 (DAE) of 10 conversations; the classical branch estimated one speaker in all 10. At 64 kbit/s without noise the raw WER was 71.4 % (4 kHz/16 bit), 55.1 % (8 kHz/8 bit) and 91.5 % (16 kHz/4 bit). Mean RTF with predicted turns went from 0.24–0.34 in E0 to 0.75–0.90 in E1 and 1.00–1.02 in E3; E0 and E3 ran at the same time as E1 on the same CPU.

## Poster and system tests — 5 December 2026, afternoon

* Poster (phase D): `docs/Poster_NoiseASR_A1.pptx`, A1 portrait, built by `docs/informe/generar_poster.py` from `docs/informe/trazabilidad.json` only; no new measurement. Every number in its text is computed from that file, and the script stops if a sentence no longer matches the data (for example, which branch wins with impulsive noise at 20 dB). The summed E1 WER it computes (raw 64.2 %, classical 69.2 %, DAE 58.8 %) matches the report. With `--pdf` it exports through PowerPoint (`docs/informe/exportar_pdf.ps1`, print intent), puts back the original images, because PowerPoint lowers them to 200 ppi, and runs `docs/informe/revisar_pdf.py`: page 59.4 × 84.1 cm, every image at 300 ppi or more, smallest text 20 pt (only the two subscript letters of f_s are smaller), all text inside the page, Arial embedded. The PDF stays outside Git. The authors' academic programme is still missing from the header.
* System tests in WSL on `main` at `66cb629` (`wsl-setup/pruebas_sistema.sh`, log `logs/pruebas_20261205_160451.log`): ruff «All checks passed!»; unit tests «51 passed, 1 deselected, 1 warning in 16.72s»; integration test with the trained models «1 passed, 51 deselected, 1 warning in 55.10s»; `scripts.health` exit 0 with asr, dae and speaker ready.
* End-to-end HTTP test (`wsl-setup/prueba_api.py`, log `logs/prueba_api_20261205_161600.json`, 0 failed checks) against `uvicorn app.main:app` on 127.0.0.1:8000, the API the browser page uses. Input: held-out test conversation `syn_test_0001` (48.25 s, 2 reference speakers, 144 reference words). WER is over the whole text; the server's own scoring after uploading the reference gave the same WER.

  | Upload | Wait for result | WER raw / classical / DAE | Speakers found |
  |---|---|---|---|
  | WAV, all branches | 42.0 s | 14.6 / 21.5 / 9.7 % | 2 / 1 / 2 |
  | WebM/Opus 48 kHz (browser microphone format) | 45.0 s | 16.7 / 27.1 / 9.7 % | 2 / 1 / 2 |
  | MP3 96 kbit/s, raw only | 12.0 s | 16.0 % | 3 |
  | WAV through the simulator: white noise 10 dB, 8 kHz, 8 bit | 144.1 s | 79.9 / 79.9 / 80.6 % | 1 / 1 / 1 |

  The simulator result reports 64 kbit/s. Every job also served TXT and RTTM per branch, JSON and CSV, the original, input and branch audio, the input waveform, a PNG spectrogram and the reference scoring. `DELETE` answered 200, the job then answered 404, and `runtime/jobs` was empty afterwards. Rejections: a `.txt` file 415 `UNSUPPORTED_FORMAT`; the name `../x.wav` 422 `INVALID_FILENAME`; `bit_depth` 12 422 `INVALID_SETTINGS`; a foreign `Origin` 403 `ORIGIN_REJECTED`; 0.5 s and 301 s of audio 422 `INVALID_DURATION`; a 53 MB file 413 `UPLOAD_TOO_LARGE`. This is one conversation, so it checks that the system works, not how well it works on average.
* Not tested by the agent: a live microphone in the browser and the page's buttons. That needs the users (phase F).

## Slides, poster V2 and a web API integration test — 6 December 2026, early morning

* The first poster is kept as V1: `docs/Poster_NoiseASR_A1_v1.pptx` (renamed in Git; `generar_poster.py` now writes that name). Poster V2, `docs/Poster_NoiseASR_A1_v2.pptx` from `docs/informe/generar_poster_v2.py`, follows the UNAL visual identity guide (palette sampled from the shield: green `94B43B`, dark green `3E6B3F`, red `9E1B32`, grey `575756`; shield on white; institutional band) and puts the main finding at the top. Its PDF passed `revisar_pdf.py`: 59.4 × 84.1 cm, every image at 300 ppi or more, smallest body text 20 pt, Arial embedded.
* New real-data figure: spectrograms of `syn_test_0000`, first 6 s, condition `white_10dB` of E1 run `20261130_122149_61a8ac`, read from the WAV files that run saved (`clean_reference.wav`, `condition.wav`, `predicted/dae.wav`). Its source paths, the SNR of each file against the clean reference and the recording's WER are in `docs/informe/trazabilidad_extra.json`, together with a summary of the 5 December API test log.
* Slides: `docs/Presentacion_NoiseASR.pptx` from `docs/informe/generar_diapositivas.py`, 11 slides at 16:9, one per point of the teacher's structure, with speaker notes. The PDF passed `revisar_pdf.py` at 150 ppi; body text 14 pt or more, footers 12 pt. Every number comes from `trazabilidad.json` or `trazabilidad_extra.json`, and the script stops if a sentence no longer matches the data.
* New test `tests/integration/test_api_real.py`: through FastAPI's `TestClient` with the trained models and a temporary runtime folder, it uploads held-out conversation `syn_test_0001` as WAV and as WebM/Opus, checks the three branches, exports, reference scoring and deletion. It requires reference-scored raw WER below 50 % (E0 mean: 20.6 %) and WebM within 15 points of WAV. Run in WSL against `main` code: «1 passed, 1 warning in 98.34s». It is marked `integration`, so CI skips it.
* Prepared, not run: `wsl-setup/noche_e1e3_10.sh` repeats E1 and E3 with the 10 test conversations instead of 3 (about 7 to 8 hours of CPU), after the system tests. The report text that says E1 and E3 used three recordings (`generar_preinforme.py`, around line 1243) must be updated if that run is used.

## E1 and E3 with 10 recordings — 6 December 2026

* `wsl-setup/noche_e1e3_10.sh`, launched in tmux at 00:32 on `main` at `66cb629`, first ran `scripts.health` (ok) and the system tests (`logs/pruebas_20261206_003229.log`: ruff «All checks passed!», «51 passed, 1 deselected, 1 warning in 15.69s», integration «1 passed, 51 deselected, 1 warning in 55.86s»), then E1 and E3 in two lanes with one thread each and predicted turns, without `--limit`.
* E1: `results/20261206_003353_dbd9b4`, 10 recordings × 21 conditions, 630 rows, 0 failures, 438 min. E3: `results/20261206_003415_6625a9`, 10 recordings × 18 conditions, 540 rows, 0 failures, 457 min. Both wrote a full report (no `PARTIAL`). The runs from 30 November with 3 recordings stay in `results/` and are no longer used by the report.
* Summed E1 WER: raw 65.6 %, classical 70.4 %, DAE 59.1 % (3 recordings: 64.2 / 69.2 / 58.8 %). Hum at −10 dB: DAE 29.7 %, raw 58.3 %. White noise at 20 dB: DAE 31.4 %, raw 56.1 %. Impulsive noise at 20 dB: classical 56.1 %, raw 65.0 %, DAE 74.1 %. E3 without noise, raw: 20.6 % at 16 kHz/16 bit (the same as E0, as expected for the same audio), 56.7 % at 8 kHz/8 bit, 78.2 % at 4 kHz/16 bit, 91.9 % at 16 kHz/4 bit. Mean RTF with predicted turns: E1 0.76 / 0.90 / 0.79, E3 1.02 / 1.02 / 0.97, with E1 and E3 sharing the CPU.
* Rebuilt from these runs with no change to the system: figures and `trazabilidad.json`, the final report (57 pages as PDF; cover «Versión del 6 de diciembre de 2026»; methodology, schedule and reproduction commands now say E1 and E3 used the same 10 recordings), poster V2 and the slides. Every sentence check in `generar_poster_v2.py` and `generar_diapositivas.py` still held, so the findings did not change. Poster V1 is kept as it was, with the 3-recording numbers. `docs/informe/pruebas.json` now records the 6 December test run.

## Short report for printing — 7 December 2026

* `docs/Informe_Resumido_NoiseASR.docx`, built by `docs/informe/generar_informe_resumido.py` from the same `trazabilidad.json`, `trazabilidad_extra.json` and `pruebas.json` as the full report; no new measurement. It subclasses the full report's `Informe` class, keeps the teacher's ten sections and reuses its computed facts (hypothesis evidence, objective status, conclusions), with sentence checks that stop the build if a claim no longer matches the data. It leaves out the annexes, the per-condition E1 and E3 tables, the synthetic DSP controls and figures 2–8 and 11.
* Word reported 15 pages as PDF, 4 figures (cover shield included), 9 tables, 7 equation lines and 16 references, with every cross-reference resolved. The text scan found no «None», «nan» or unresolved numbers. The PDF stays outside Git.

## Final report revision — 8 December 2026

* The full report now distinguishes the clustering fallback (0.35) from the calibrated threshold (0.60) and identifies the 30.7 % WER as the development reference on clean, segmented speech. It specifies the default acoustic bandpass used in E1 and quotes WER and mean RTF from the same experiment. The appendix documents the source of the historical HTTP test and keeps the E0/E5 command copyable. The measured results come from the existing traces.
* `generar_preinforme.py` resolved the figure and table references. `revisar_word.ps1 -Pdf` updated the table of contents and exported 57 pages with 72 equations, 29 tables, 11 figures and the cover shield. The PDF has the same 109 link targets as the earlier export. A 96 dpi raster comparison found 52 identical pages. The five changed pages (16, 38, 39, 50 and 55) were visually checked at 120 dpi. The versioned Word file matches the revised PDF delivered separately.

* Revised the supplied 24-slide PowerPoint and oral guide for a scheduled 23-minute talk. PowerPoint exported all 24 slides and Word exported the 13-page guide for visual review. Package checks confirmed that all 24 speaker notes match the guide and that the schedule runs continuously from 00:00 to 23:00. The guide describes the recorded WAV test using the existing trace.
* Exported a separate 3:12 summary video at 1280 × 720 (H.264 video and AAC audio). The narration was synthesized locally in Spanish and is identified on the title card. The video uses the existing spectrogram and benchmark results. The four delivery files are in the local `entrega_revisada/` directory. The submitted poster was preserved.

* Prepared the GitHub delivery under `docs/entrega_final/`. SHA-256 checks confirmed that the three tracked deliverables match the local final copies byte for byte. The PDF has 57 pages, and the PowerPoint and Word packages passed ZIP integrity checks. The README links to the documentation and the release reserved for the MP4.

## Final demonstration video — 12 December 2026

* The final video runs 2:36 at 1920 × 1080. It retains the recorded transcription comparison at 1:28 and adds the diarization example at 1:49. The added audio comes from `syn_test_0001`, E1 `hum_10dB`, run `20261206_003353_dbd9b4`, excerpt 25.05–37.50 s. The archived DAE output assigns the two displayed voices to `SPEAKER_02` and `SPEAKER_01`. It estimated two speakers with no count supplied. The full recording had 25.14% diarization error.
* The reference timings and saved JSON were checked against their RTTM files. The exported audio was checked against both voices of the example. The MP4 SHA-256 is `606de7f5d5e6dba2aab74eb0f84e378ca39a19e707f8b539727ec9e970629ede`.
