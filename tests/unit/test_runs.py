import json

import pandas as pd
import pytest

from scripts.rebuild_report import rebuild
from speechlab.config import load_config
from speechlab.evaluation.benchmark import append_jsonl
from speechlab.models.kaldi_adapter import COMMAND_TIMEOUT_S, decode_timeout


def test_decode_timeout_grows_with_audio_and_keeps_the_old_floor():
    assert decode_timeout(0) == COMMAND_TIMEOUT_S
    assert decode_timeout(-3) == COMMAND_TIMEOUT_S
    # A 300 s input still fits at a real-time factor of 3, besides loading the graph.
    assert decode_timeout(300) >= COMMAND_TIMEOUT_S + 3 * 300
    assert decode_timeout(120) < decode_timeout(240)


def row(branch, errors, words):
    return {
        "experiment_id": "E0",
        "condition": "clean",
        "oracle_turns": False,
        "branch": branch,
        "recording_id": "syn_test_0000",
        "status": "completed",
        "noise_id": "none",
        "target_snr_db": None,
        "wer_S": errors,
        "wer_D": 0,
        "wer_I": 0,
        "wer_N": words,
        "der_miss": 1.0,
        "der_fa": 0.0,
        "der_conf": 1.0,
        "der_ref_seconds": 20.0,
        "wer": errors / words,
        "der": 0.1,
        "count_error": 0,
        "count_exact": True,
        "rtf": 0.5,
        "snr_output_db": None,
    }


def test_saved_rows_rebuild_the_report_of_a_stopped_run(tmp_path):
    append_jsonl(tmp_path / "rows.jsonl", [row("raw", 10, 40)])
    append_jsonl(tmp_path / "rows.jsonl", [row("dae", 20, 40)])
    append_jsonl(tmp_path / "failures.jsonl", [{"error": "one branch failed"}])
    lines = (tmp_path / "rows.jsonl").read_text().splitlines()
    assert [json.loads(line)["branch"] for line in lines] == ["raw", "dae"]

    assert rebuild(tmp_path, load_config("configs/smoke.yaml")) == (2, 1)
    aggregate = pd.read_csv(tmp_path / "aggregate.csv").set_index("branch")
    assert aggregate.loc["raw", "wer"] == pytest.approx(0.25)
    assert aggregate.loc["dae", "wer"] == pytest.approx(0.5)
    failures = json.loads((tmp_path / "failures.json").read_text())
    assert failures[-1]["partial"] is True
    assert (tmp_path / "PARTIAL").exists()


def test_rebuild_refuses_a_complete_run_and_an_empty_one(tmp_path):
    config = load_config("configs/smoke.yaml")
    with pytest.raises(SystemExit):
        rebuild(tmp_path, config)
    (tmp_path / "aggregate.csv").write_text("experiment_id\n")
    with pytest.raises(SystemExit):
        rebuild(tmp_path, config)
