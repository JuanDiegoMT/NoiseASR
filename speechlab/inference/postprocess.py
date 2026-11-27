def validate_segments(segments, duration):
    previous = 0.0
    for segment in segments:
        if (
            not (0 <= segment["start_s"] < segment["end_s"] <= duration + 1e-6)
            or segment["start_s"] < previous - 1e-6
        ):
            raise ValueError("Invalid or overlapping predicted intervals")
        if not segment["speaker_id"]:
            raise ValueError("Missing anonymous speaker ID")
        previous = segment["end_s"]
    return segments


def rttm(segments, recording_id):
    return "".join(
        f"SPEAKER {recording_id} 1 {s['start_s']:.6f} {s['end_s'] - s['start_s']:.6f} <NA> <NA> {s['speaker_id']} <NA> <NA>\n"
        for s in segments
    )


def transcript_text(segments):
    return "\n".join(
        f"[{s['start_s']:.3f}–{s['end_s']:.3f}] {s['speaker_id']}: {s['text']}" for s in segments
    )
