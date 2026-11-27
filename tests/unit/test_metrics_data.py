import io
import tarfile

import pytest

from scripts.download_data import extract_archive
from speechlab.config import load_config
from speechlab.data.manifests import audit_splits
from speechlab.evaluation.metrics import cpwer, diarization_counts, score_predictions, word_counts


def segment(speaker, a, b, text=""):
    return dict(speaker_id=speaker, start_s=a, end_s=b, text=text)


def test_wer_hand_cases_and_null():
    counts = word_counts("one two three", "one four five six")
    assert counts["wer"] == 1
    assert counts["wer_S"] == 2 and counts["wer_I"] == 1
    assert word_counts("", "inserted")["wer"] is None
    assert word_counts("", "inserted")["wer_I"] == 1
    assert all(x is None for x in score_predictions(None, []).values())


def test_cpwer_missing_extra_and_permutation():
    reference = [segment("a", 0, 1, "hello there"), segment("b", 1, 2, "good morning")]
    hypothesis = [segment("x", 0, 1, "good morning"), segment("y", 1, 2, "hello there")]
    assert cpwer(reference, hypothesis) == 0
    assert cpwer(reference, hypothesis[:1]) == 0.5
    assert cpwer(reference[:1], hypothesis) == 1


def test_der_label_permutation_miss_false_alarm():
    ref = [segment("a", 0, 1), segment("b", 2, 3)]
    hyp = [segment("y", 0, 1), segment("x", 2, 3)]
    assert diarization_counts(ref, hyp, 4, collar=0)["der"] == 0
    score = diarization_counts(ref, [segment("x", 0, 1), segment("x", 3, 4)], 4, collar=0)
    assert score["der_miss"] == 1 and score["der_fa"] == 1
    assert score["der"] == 1


def test_split_leakage():
    base = dict(speaker_id="a", sha256="hash", utt_id="u", duration_s=1)
    with pytest.raises(ValueError, match="leakage"):
        audit_splits({"train": [base], "test": [base]})


def test_config_and_adam_only(tmp_path):
    assert load_config("configs/final.yaml").dae.max_hours == 50
    path = tmp_path / "bad.yaml"
    path.write_text("dae: {optimizer: SGD}")
    with pytest.raises(ValueError):
        load_config(path)


def test_archive_traversal(tmp_path):
    path = tmp_path / "evil.tar.gz"
    with tarfile.open(path, "w:gz") as archive:
        info = tarfile.TarInfo("../outside")
        info.size = 3
        archive.addfile(info, io.BytesIO(b"bad"))
    with pytest.raises(ValueError, match="Unsafe"):
        extract_archive(path, tmp_path / "extract")
