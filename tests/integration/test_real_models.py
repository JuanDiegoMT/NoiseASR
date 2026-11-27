from pathlib import Path

import pytest

from app.services.model_registry import ModelRegistry
from scripts.run_demo import analyze_file
from speechlab.config import load_config
from speechlab.data.manifests import read_jsonl

pytestmark = pytest.mark.integration


def test_real_unseen_conversation_all_branches(tmp_path):
    config = load_config()
    health = ModelRegistry(config).readiness()
    if not all(health[k]["ready"] for k in ["asr", "dae", "speaker"]):
        pytest.skip("Real trained Kaldi, DAE and speaker bundles are required; run make train-smoke")
    manifest = Path(config.data_dir) / "manifests/smoke/conversations_test.jsonl"
    if not manifest.exists():
        pytest.skip("Licensed held-out synthetic conversation manifest unavailable")
    row = read_jsonl(manifest)[0]
    result, _ = analyze_file(row["clean_path"], config, tmp_path / "real")
    assert result["status"] == "completed"
    for branch in result["branches"].values():
        assert branch["segments"]
        assert any(s["text"] for s in branch["segments"])
        assert branch["speaker_count"] == len({s["speaker_id"] for s in branch["segments"]})
        assert all(s["confidence"] is None for s in branch["segments"])
