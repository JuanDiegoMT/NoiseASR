.PHONY: setup data-smoke train-smoke test demo benchmark serve health
PYTHON ?= .venv/bin/python

setup:
	python3.11 -m venv .venv
	$(PYTHON) -m pip install -r requirements.lock
	$(PYTHON) -m pip install --no-deps -e .
	bash scripts/setup_kaldi.sh

data-smoke:
	$(PYTHON) -m scripts.download_data --profile smoke --datasets librispeech musan lm
	$(PYTHON) -m scripts.prepare_data --profile smoke
	$(PYTHON) -m scripts.generate_conversations --profile smoke

train-smoke:
	bash scripts/train_asr.sh --profile smoke
	$(PYTHON) -m speechlab.training.train_dae --config configs/smoke.yaml --device auto
	$(PYTHON) -m speechlab.training.train_speaker --config configs/smoke.yaml --device auto
	$(PYTHON) -m scripts.tune_diarization --config configs/smoke.yaml
	$(PYTHON) -m scripts.validate_models --profile smoke

test:
	$(PYTHON) -m pytest -q
	$(PYTHON) -m ruff check app speechlab scripts experiments tests

demo:
	$(PYTHON) -m scripts.run_demo --profile smoke --audio "$(AUDIO)"

benchmark:
	$(PYTHON) -m speechlab.evaluation.benchmark --config configs/smoke.yaml

serve:
	$(PYTHON) -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1

health:
	$(PYTHON) -m scripts.health
