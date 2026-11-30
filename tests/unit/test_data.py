import hashlib
import json
import shutil

import numpy as np
import pytest
import soundfile as sf

from speechlab.data.ami import prepare_ami_session
from speechlab.data.librispeech import parse_librispeech, write_kaldi
from speechlab.data.manifests import atomic_json, audit_splits, read_jsonl, sha256, write_jsonl
from speechlab.data.musan import prepare_noise
from speechlab.data.synthetic import GAP_RANGE_S, LENGTH_RANGE_S, generate_conversation

SR = 16000


def tone(seconds, frequency, seed=0):
    t = np.arange(int(seconds * SR)) / SR
    noise = np.random.default_rng(seed).normal(size=len(t))
    return (0.3 * np.sin(2 * np.pi * frequency * t) + 0.01 * noise).astype(np.float32)


def fake_librispeech(root, speakers=("19", "198"), utts=3, seconds=6.0):
    for si, speaker in enumerate(speakers):
        folder = root / speaker / "100"
        folder.mkdir(parents=True)
        lines = []
        for u in range(utts):
            utt = f"{speaker}-100-{u:04d}"
            sf.write(folder / f"{utt}.flac", tone(seconds, 200 + 40 * si + 7 * u, 10 * si + u), SR)
            lines.append(f"{utt} WORD{si} NUMBER {u}")
        (folder / f"{speaker}-100.trans.txt").write_text("\n".join(lines) + "\n")
    return root


def test_jsonl_round_trip_and_no_silent_overwrite(tmp_path):
    path = tmp_path / "m" / "rows.jsonl"
    rows = [{"b": 1, "a": "x"}, {"a": "y", "n": np.int64(3)}]
    write_jsonl(path, rows)
    assert read_jsonl(path) == [{"a": "x", "b": 1}, {"a": "y", "n": 3}]
    write_jsonl(path, rows)  # identical content is accepted
    with pytest.raises(FileExistsError):
        write_jsonl(path, rows[:1])
    write_jsonl(path, rows[:1], force=True)
    assert len(read_jsonl(path)) == 1


def test_atomic_json_and_sha256(tmp_path):
    path = atomic_json(tmp_path / "a" / "b.json", {"x": np.float32(0.5), "p": tmp_path, "v": np.arange(2)})
    assert json.loads(path.read_text()) == {"x": 0.5, "p": str(tmp_path), "v": [0, 1]}
    with pytest.raises(ValueError):
        atomic_json(tmp_path / "bad.json", {"x": float("inf")})
    assert not (tmp_path / "bad.json").exists() and not list(tmp_path.glob(".bad.json*"))
    assert sha256(path) == hashlib.sha256(path.read_bytes()).hexdigest()


def test_audit_counts_and_every_leak():
    train = [dict(utt_id="a-1", speaker_id="s1", sha256="h1", duration_s=1800)]
    test = [dict(utt_id="b-1", speaker_id="s2", sha256="h2", duration_s=3600)]
    report = audit_splits({"train": train, "test": test})
    assert report["train"]["items"] == 1 and report["train"]["hours"] == 0.5
    assert report["test"]["speakers"] == 1 and report["test"]["duplicate_audio"] == 0
    with pytest.raises(ValueError, match="leakage"):
        audit_splits({"train": train, "test": [dict(test[0], speaker_id="s1")]})
    noise_train = [dict(noise_id="n1", sha256="x1", category="white")]
    noise_test = [dict(noise_id="n2", sha256="x2", category="white")]
    with pytest.raises(ValueError, match="leakage"):
        audit_splits({"train": noise_train, "test": noise_test})


def test_parse_librispeech_and_kaldi_directory(tmp_path):
    rows = parse_librispeech(fake_librispeech(tmp_path / "train-clean-5"), "train")
    assert len(rows) == 6 and {r["speaker_id"] for r in rows} == {"librispeech:19", "librispeech:198"}
    first = rows[0]
    assert first["transcript"] == "WORD0 NUMBER 0" and first["sample_rate_hz"] == SR
    assert first["duration_s"] == pytest.approx(6.0) and first["sha256"] == sha256(first["audio_path"])
    out = write_kaldi(rows, tmp_path / "kaldi")
    utt2spk = (out / "utt2spk").read_text().splitlines()
    assert utt2spk == sorted(utt2spk)
    # validate_data_dir.sh also requires the same order when sorting on the speaker field.
    assert sorted(utt2spk, key=lambda line: (line.split()[1], line)) == utt2spk
    spk2utt = [line.split() for line in (out / "spk2utt").read_text().splitlines()]
    assert [line[0] for line in spk2utt] == ["19", "198"] and len(spk2utt[0]) == 4
    wav = (out / "wav.scp").read_text().splitlines()
    assert all(" sox " in line and line.endswith(" - |") for line in wav)
    keys = [line.split()[0] for line in utt2spk]
    assert keys == [line.split()[0] for line in wav] == [
        line.split()[0] for line in (out / "text").read_text().splitlines()
    ]


def test_parse_librispeech_refuses_unpaired_audio(tmp_path):
    root = fake_librispeech(tmp_path / "dev", speakers=("7",), utts=2)
    sf.write(root / "7" / "100" / "7-100-0009.flac", tone(1, 300), SR)
    with pytest.raises(ValueError, match="no transcript"):
        parse_librispeech(root, "dev")


def test_prepare_noise_holds_out_a_whole_category(tmp_path):
    base = tmp_path / "musan" / "noise"
    for offset, (category, count) in enumerate([("free-sound", 6), ("sound-bible", 2)]):
        (base / category).mkdir(parents=True)
        for i in range(count):
            sf.write(base / category / f"{category}-{i:04d}.wav", tone(1, 100 + 50 * i + 900 * offset, i), SR)
    shutil.copy(base / "free-sound" / "free-sound-0000.wav", base / "free-sound" / "zz-copy.wav")
    splits = prepare_noise(tmp_path, seed=3)
    assert {r["category"] for r in splits["test"]} == {"sound-bible"} and len(splits["test"]) == 2
    assert len(splits["train"]) + len(splits["dev"]) == 6 and splits["dev"]
    audit_splits(splits)


def test_generate_conversation_contract(tmp_path):
    rows = parse_librispeech(fake_librispeech(tmp_path / "ls", ("1", "2", "3"), utts=4, seconds=5.0), "test")
    noise_wav = tmp_path / "noise.wav"
    sf.write(noise_wav, 0.1 * np.random.default_rng(0).normal(size=SR * 3), SR)
    noise = [{"noise_id": "n0", "audio_path": str(noise_wav), "split": "test", "category": "white"}]
    result = generate_conversation(rows, noise, tmp_path / "syn", "syn_test_0000", "test", 2, 1042)
    segments = result["segments"]
    assert result["speaker_count"] == 2 == len({s["speaker_id"] for s in segments})
    assert 3 <= len(segments) <= 20 and LENGTH_RANGE_S[0] <= result["duration_s"] <= LENGTH_RANGE_S[1]
    gaps = [b["start_s"] - a["end_s"] for a, b in zip(segments, segments[1:])]
    assert all(GAP_RANGE_S[0] - 1e-3 <= gap <= GAP_RANGE_S[1] + 1e-3 for gap in gaps)
    sources = [s["source_utt_id"] for s in segments]
    assert len(set(sources)) == len(sources)
    transcripts = {r["utt_id"]: r["transcript"] for r in rows}
    assert all(s["text"] == transcripts[s["source_utt_id"]] for s in segments)
    clean, rate = sf.read(result["clean_path"])
    noisy, _ = sf.read(result["noisy_path"])
    assert rate == SR and len(clean) == len(noisy) == result["num_samples"]
    assert abs(result["realized_snr_db"] - result["snr_db"]) < 1e-3
    assert json.loads((tmp_path / "syn" / "syn_test_0000.json").read_text()) == result
    assert len((tmp_path / "syn" / "syn_test_0000.rttm").read_text().splitlines()) == len(segments)
    with pytest.raises(ValueError):
        generate_conversation(rows, noise, tmp_path / "syn", "too_many", "test", 4, 1)
    with pytest.raises(ValueError):
        generate_conversation(rows, noise, tmp_path / "syn", "wrong_split", "dev", 1, 1)


def test_prepare_ami_session_merges_timed_words(tmp_path):
    words = tmp_path / "words"
    words.mkdir()
    ns = 'xmlns:nite="http://nite.sourceforge.net/"'
    (words / "ES2002a.A.words.xml").write_text(
        f'<nite:root {ns}><w nite:id="1" starttime="0.5" endtime="0.8">hello</w>'
        '<w nite:id="2" starttime="0.9" endtime="1.2">there</w>'
        '<w nite:id="3" starttime="1.2" endtime="1.2" punc="true">.</w></nite:root>'
    )
    (words / "ES2002a.B.words.xml").write_text(
        f'<nite:root {ns}><w nite:id="4" starttime="2.0" endtime="2.4">yes</w></nite:root>'
    )
    audio = tmp_path / "ES2002a.wav"
    sf.write(audio, tone(3, 200), SR)
    row = prepare_ami_session("ES2002a", audio, words)
    assert row["speaker_count"] == 2 and [s["text"] for s in row["segments"]] == ["hello there", "yes"]
    assert row["segments"][0]["start_s"] == 0.5 and row["segments"][0]["end_s"] == 1.2
    assert row["duration_s"] == pytest.approx(3.0)
