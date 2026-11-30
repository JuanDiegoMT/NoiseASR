import json
import os
import tempfile
from collections import defaultdict
from pathlib import Path

from speechlab.audio.io import AudioRecord, run_command, save_audio
from speechlab.errors import SpeechLabError

REQUIRED_BUNDLE = ["final.mdl", "tree", "HCLG.fst", "words.txt", "mfcc.conf", "metadata.json"]
COMMAND_TIMEOUT_S = 180
DECODE_TIMEOUT_PER_AUDIO_S = 4


def decode_timeout(audio_seconds):
    """Time limit for one gmm-latgen-faster call over all turns of a recording.

    The call loads HCLG.fst and then decodes every turn, so its time grows with the audio.
    The fixed 180 s limit could cut off long or noisy inputs inside the 1-300 s range;
    4 s per second of audio leaves room for a slow real-time factor on CPU.
    """
    return COMMAND_TIMEOUT_S + DECODE_TIMEOUT_PER_AUDIO_S * max(0.0, float(audio_seconds))


class KaldiASR:
    def __init__(self, bundle, kaldi_root):
        self.bundle, self.root = Path(bundle).resolve(), Path(kaldi_root).resolve()
        missing = [name for name in REQUIRED_BUNDLE if not (self.bundle / name).is_file()]
        if missing:
            raise SpeechLabError("MODEL_NOT_READY", f"Kaldi bundle missing: {', '.join(missing)}", 503)
        self.metadata = json.loads((self.bundle / "metadata.json").read_text())
        self.env = dict(os.environ)
        paths = [self.root / "src" / part for part in ["bin", "featbin", "gmmbin", "latbin", "fstbin"]]
        self.env["PATH"] = os.pathsep.join(map(str, paths)) + os.pathsep + self.env.get("PATH", "")

    def _run(self, args, cwd, timeout=COMMAND_TIMEOUT_S):
        return run_command(list(map(str, args)), timeout=timeout, cwd=cwd, env=self.env)

    def transcribe(self, audio, turns, config=None):
        config = config or self.metadata.get("decode", {})
        if not turns:
            return []
        segments, speakers = [], defaultdict(list)
        with tempfile.TemporaryDirectory(prefix="speechlab_kaldi_") as temp:
            work = Path(temp)
            wavs, utt2spk = [], []
            # Long turns split deterministically at <=30s. No context added, hence no duplication.
            for turn in turns:
                start = turn.start_s
                while start < turn.end_s - 1 / audio.sample_rate:
                    end = min(turn.end_s, start + 30)
                    key = f"u{len(segments):06d}"
                    safe_speaker = (
                        f"s{len(speakers):04d}"
                        if turn.speaker_id not in speakers
                        else speakers[turn.speaker_id][0]
                    )
                    if turn.speaker_id not in speakers:
                        speakers[turn.speaker_id].append(safe_speaker)
                    speakers[turn.speaker_id].append(key)
                    wave_path = work / f"{key}.wav"
                    save_audio(
                        wave_path,
                        AudioRecord(
                            audio.samples[round(start * audio.sample_rate) : round(end * audio.sample_rate)],
                            audio.sample_rate,
                        ),
                    )
                    wavs.append(f"{key} {wave_path}\n")
                    utt2spk.append(f"{key} {safe_speaker}\n")
                    segments.append(
                        {
                            "segment_id": key,
                            "speaker_id": turn.speaker_id,
                            "start_s": start,
                            "end_s": end,
                            "text": "",
                            "confidence": None,
                        }
                    )
                    start = end
            (work / "wav.scp").write_text("".join(wavs))
            (work / "utt2spk").write_text("".join(utt2spk))
            (work / "spk2utt").write_text("".join(f"{v[0]} {' '.join(v[1:])}\n" for v in speakers.values()))
            self._run(
                [
                    "compute-mfcc-feats",
                    f"--config={self.bundle / 'mfcc.conf'}",
                    "scp:wav.scp",
                    "ark:mfcc.ark",
                ],
                work,
            )
            self._run(["compute-cmvn-stats", "--spk2utt=ark:spk2utt", "ark:mfcc.ark", "ark:cmvn.ark"], work)
            self._run(
                [
                    "apply-cmvn",
                    "--norm-vars=false",
                    "--utt2spk=ark:utt2spk",
                    "ark:cmvn.ark",
                    "ark:mfcc.ark",
                    "ark:normalized.ark",
                ],
                work,
            )
            self._run(["add-deltas", "--delta-order=2", "ark:normalized.ark", "ark:deltas.ark"], work)
            speech_s = sum(s["end_s"] - s["start_s"] for s in segments)
            self._run(
                [
                    "gmm-latgen-faster",
                    "--max-active=7000",
                    "--beam=13",
                    "--lattice-beam=6",
                    f"--acoustic-scale={config.get('acoustic_scale', 0.1)}",
                    "--allow-partial=true",
                    self.bundle / "final.mdl",
                    self.bundle / "HCLG.fst",
                    "ark:deltas.ark",
                    "ark:lattice.ark",
                ],
                work,
                timeout=decode_timeout(speech_s),
            )
            self._run(
                [
                    "lattice-add-penalty",
                    f"--word-ins-penalty={config.get('word_insertion_penalty', 0)}",
                    "ark:lattice.ark",
                    "ark:penalized.ark",
                ],
                work,
            )
            self._run(
                [
                    "lattice-best-path",
                    f"--lm-scale={config.get('lm_weight', 10)}",
                    "ark:penalized.ark",
                    "ark,t:best.txt",
                ],
                work,
            )
            symbols = {}
            for line in (self.bundle / "words.txt").read_text().splitlines():
                word, number = line.rsplit(" ", 1)
                symbols[int(number)] = word
            paths = {}
            for line in (work / "best.txt").read_text().splitlines():
                key, *ids = line.split()
                paths[key] = " ".join(
                    symbols[int(i)] for i in ids if int(i) and not symbols[int(i)].startswith("#")
                )
            for segment in segments:
                if segment["segment_id"] not in paths:
                    raise SpeechLabError("EMPTY_LATTICE", "Kaldi produced no best path for a turn", 503)
                segment["text"] = paths[segment["segment_id"]]
        return segments
