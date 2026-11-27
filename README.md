# NoiseASR (SpeechLab)

Local noise-robust continuous English speech research: raw / classical / convolutional denoising enhancement → WebRTC VAD → learned speaker embeddings and clustering → **Kaldi GMM-HMM** → speaker-attributed transcript. Newly trained neural models use **Adam**; Kaldi uses conventional maximum-likelihood re-estimation and alignment.

**Implementation is under validation. No trained production bundle or measured speech-quality claim is shipped.** Read [milestone status](docs/STATUS.md), [actual verification](docs/VERIFICATION.md), and [decisions](docs/DECISIONS.md). Missing models produce `MODEL_NOT_READY`; there are no production fixture transcripts. The complete [technical specification](NOISE_ROBUST_ASR_PROJECT_SPEC.md) is preserved.

## Environment

Use Ubuntu/WSL2, Python 3.11, a local browser, and one Uvicorn worker. CPU inference is supported. No API key is needed. Tested package versions are in `requirements.lock`; Kaldi's verified source commit is in `artifacts/kaldi_version.txt`. Windows executable aliases are not the project Python.

```bash
sudo apt-get update
sudo apt-get install -y build-essential git cmake ffmpeg sox libsox-fmt-all \
  libsndfile1 libopenblas-dev liblapacke-dev pkg-config gfortran zlib1g-dev automake autoconf libtool wget unzip python3-venv
# With Python 3.11 installed:
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.lock
python -m pip install --no-deps -e .
python -m scripts.health
bash scripts/setup_kaldi.sh
```

The checked-in lock records installed versions, rather than speculative compatibility. It is for CPython 3.11 on Linux with the CPU PyTorch index. Optional Transformers/LLM dependencies are excluded; the optional summary control is disabled.

For this Windows-mounted workspace, an isolated Linux cache avoids the observed slow WSL/NTFS metadata and shared-library reads:

```bash
bash scripts/bootstrap_linux_runtime.sh
source "$HOME/.cache/speechlab-runtime/.venv/bin/activate"
export SPEECHLAB_KALDI_ROOT="$HOME/.cache/speechlab-runtime/kaldi"
bash scripts/setup_kaldi.sh
```

Source remains in this repository; this changes the runtime/build location only. A native Linux checkout is preferable for long training runs. Do not assume WSL's virtual free disk figure is actual host free space. Inspect both `df -h / /mnt/c` before scaling.

## Smoke procedure

Run milestones in order; later source modules can be inspected/tested independently, but that does not satisfy an earlier training gate.

```bash
python -m scripts.download_data --profile smoke --datasets librispeech musan lm
python -m scripts.prepare_data --profile smoke
python -m scripts.generate_conversations --profile smoke
bash scripts/train_asr.sh --profile smoke --jobs 2
python -m speechlab.training.train_dae --config configs/smoke.yaml --device auto
python -m speechlab.training.train_speaker --config configs/smoke.yaml --device auto
python -m scripts.tune_diarization --config configs/smoke.yaml
python -m scripts.validate_models --profile smoke
python -m pytest -q
python -m scripts.run_demo --profile smoke --audio /path/to/actual/held-out.wav
python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E0 --limit 1
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Open [the local page](http://127.0.0.1:8000). Health discloses missing artifacts. Uploads can be inspected while models are unavailable, but voiced analysis fails instead of returning invented speech. Silence and DSP tests are not proof of continuous-speech recognition.

`make setup`, `make data-smoke`, `make train-smoke`, `make test`, `make demo AUDIO=/path/file.wav`, `make benchmark`, `make serve`, and `make health` wrap these commands. Set `PYTHON=/path/to/python` for a Linux-cache environment.

## Training and artifacts

All neural CLIs expose `--config`, `--device`, `--seed`, `--resume` (trusted local `last.pt` only), and `--output`. `--max-steps` is an explicitly recorded per-epoch sanity cap, not completion of the full training schedule. Existing inference bundles are not overwritten on a new training invocation. Resume verifies dataset/config hashes and restores model, Adam, scheduler and RNG state. CPU runs use bounded threads.

DAE: 512-point centered Hann STFT, 128-sample hop, 32768-sample crop, padded 264×264 true convolutional bottleneck, masked L1 log-magnitude loss, noisy phase, exact-length normalized overlap-add. Speaker model: masked 40-mel TDNN, 128-dimensional unit embeddings, training-only classifier, unseen-speaker cosine EER for selection. Per-window mel normalization is identical in training/inference. No held-out speaker ID is a training target.

Kaldi: monophones → train alignment → delta/delta-delta triphones → small trigram graph. Offline inference creates safe turn IDs and MFCC/CMVN/delta features without reference text. CMVN groups all turns for each recording-local predicted speaker. Long turns split at 30 seconds without context. Bundle metadata records the recipe commit, data hashes, feature settings and decoder defaults. Review development scores before freezing final evaluation.

`artifacts/<profile>/{dae,speaker}/inference.pt` and `training_manifest.json`, plus `artifacts/<profile>/asr/` are required. The ASR bundle includes `final.mdl`, `tree`, `HCLG.fst`, `words.txt`, `mfcc.conf`, phone/lexicon files and `metadata.json`. See [model card](docs/MODEL_CARD.md).

## Verification and experiments

```bash
python -m pytest -q -m 'not integration'
python -m pytest -q -m integration
python -m ruff check app speechlab scripts experiments tests
python -m scripts.dsp_demo
```

Fast tests use genuine generated signals and real FFmpeg, SQLite, HTTP routing and neural gradient updates. The marked integration test requires real trained bundles and licensed held-out speech, otherwise it explicitly skips. No corpus download occurs during tests. See [browser checklist](docs/DEMO.md) for the hardware microphone/permission gate.

Benchmarks save exact configuration, package/model/dataset hashes, branch-level attempts, failures, aggregate error counts, paired recording bootstrap intervals and generated figures under ignored `results/`. `--turns predicted|oracle|both` keeps oracle ablations separate. No-reference rates stay null. The standalone DSP demonstration uses synthetic sinusoids and makes no ASR performance claim. [Experiment scope and remaining work](docs/EXPERIMENTS.md) are explicit.

Final-profile training/experiments are gated on actual smoke validation. Downloading larger corpora before smoke passes is unnecessary. Use separate final manifests and inspect host disk, RAM, and expected training cost first.

## Privacy

Local only; bind `127.0.0.1`. Jobs default to 24-hour retention. Corrections are separate immutable reference revisions. Contributions require a separate unchecked permission checkbox, are copied into a pending review queue, and never trigger training. Deleting a job preserves a separately consented contribution until withdrawal. Withdrawal deletes its local audio/annotation copy; previously trained weights may require retraining. Do not store private recordings, embeddings, datasets, results or checkpoints in Git. See [privacy details](docs/PRIVACY.md).
