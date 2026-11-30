"""AMI sessions from official NXT word annotations, for held-out evaluation only (spec 11.2).

Segments are runs of timed words by one speaker. Overlap, UEM and transcript policy still need
human review before any E6 result is reported (DATA.md).
"""

import xml.etree.ElementTree as ElementTree
from pathlib import Path

import soundfile as sf

from speechlab.data.manifests import sha256

MERGE_GAP_S = 0.5


def prepare_ami_session(session, audio, words_dir, merge_gap_s=MERGE_GAP_S):
    audio = Path(audio).resolve()
    if not audio.is_file():
        raise FileNotFoundError(f"AMI audio not found: {audio}")
    files = sorted(Path(words_dir).glob(f"{session}.*.words.xml"))
    if not files:
        raise FileNotFoundError(f"No NXT word files for {session} in {words_dir}")
    words = []
    for path in files:
        speaker = f"ami:{session}:{path.name.split('.')[1]}"
        for element in ElementTree.parse(path).getroot().iter():
            if element.tag.rsplit("}", 1)[-1] != "w" or element.get("punc") == "true":
                continue
            start, end, text = element.get("starttime"), element.get("endtime"), (element.text or "").strip()
            if start is None or end is None or not text:
                continue
            words.append((float(start), float(end), speaker, text))
    if not words:
        raise ValueError(f"No timed words found for {session}")
    segments = []
    for start, end, speaker, text in sorted(words):
        last = segments[-1] if segments else None
        if last and last["speaker_id"] == speaker and start - last["end_s"] <= merge_gap_s:
            last["end_s"] = max(last["end_s"], end)
            last["text"] += " " + text
            last["words"] += 1
        else:
            segments.append({"speaker_id": speaker, "start_s": start, "end_s": end, "text": text, "words": 1})
    info = sf.info(str(audio))
    return {
        "recording_id": session,
        "audio_path": str(audio),
        "split": "test",
        "source": "ami",
        "segments": segments,
        "speaker_count": len({s["speaker_id"] for s in segments}),
        "duration_s": info.frames / info.samplerate,
        "sha256": sha256(audio),
        "segment_policy": f"same-speaker words merged across gaps <= {merge_gap_s} s; overlap not resolved",
        "review_required": True,
    }
