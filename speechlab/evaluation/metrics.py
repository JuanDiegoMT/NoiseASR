import re
import unicodedata

import jiwer
import numpy as np
from scipy.optimize import linear_sum_assignment


def normalize(text):
    # Lowercase; Unicode punctuation removed except internal apostrophes. No number expansion.
    text = unicodedata.normalize("NFKC", text).lower().replace("’", "'")
    text = "".join(" " if unicodedata.category(c).startswith("P") and c != "'" else c for c in text)
    return re.sub(r"\s+", " ", text).strip()


def word_counts(reference, hypothesis):
    r, h = normalize(reference), normalize(hypothesis)
    score = jiwer.process_words(r, h)
    n = len(r.split())
    return {
        "wer": (score.substitutions + score.deletions + score.insertions) / n if n else None,
        "wer_S": score.substitutions,
        "wer_D": score.deletions,
        "wer_I": score.insertions,
        "wer_N": n,
        "empty_reference_words": n == 0,
    }


def cpwer(reference, hypothesis):
    def streams(segments):
        result = {}
        for s in sorted(segments, key=lambda s: s["start_s"]):
            result.setdefault(s["speaker_id"], []).append(s.get("text", "") or "")
        return [" ".join(v) for _, v in sorted(result.items())]

    r, h = streams(reference), streams(hypothesis)
    size = max(len(r), len(h))
    if not size:
        return None
    r += [""] * (size - len(r))
    h += [""] * (size - len(h))
    costs = np.zeros((size, size))
    for i in range(size):
        for j in range(size):
            c = word_counts(r[i], h[j])
            costs[i, j] = c["wer_S"] + c["wer_D"] + c["wer_I"]
    ri, hi = linear_sum_assignment(costs)
    denominator = sum(len(normalize(s).split()) for s in r)
    return float(costs[ri, hi].sum() / denominator) if denominator else None


def diarization_counts(reference, hypothesis, duration, collar=0.25, skip_overlap=True):
    from pyannote.core import Annotation, Segment, Timeline
    from pyannote.metrics.diarization import DiarizationErrorRate

    def annotation(rows):
        a = Annotation()
        for index, row in enumerate(rows):
            a[Segment(row["start_s"], row["end_s"]), index] = row["speaker_id"]
        return a

    scorer = DiarizationErrorRate(collar=collar, skip_overlap=skip_overlap)
    parts = scorer(
        annotation(reference), annotation(hypothesis), uem=Timeline([Segment(0, duration)]), detailed=True
    )
    total = parts["total"]
    return {
        "der": (parts["missed detection"] + parts["false alarm"] + parts["confusion"]) / total
        if total
        else None,
        "der_miss": parts["missed detection"],
        "der_fa": parts["false alarm"],
        "der_conf": parts["confusion"],
        "der_ref_seconds": total,
        "der_collar_s": collar,
        "der_skip_overlap": skip_overlap,
    }


def snr(clean, estimate):
    s, y = np.asarray(clean, np.float64), np.asarray(estimate, np.float64)
    if s.shape != y.shape:
        raise ValueError("Reference audio must have exact alignment/length")
    power, residual = float(s @ s), float((s - y) @ (s - y))
    return {
        "value_db": float(10 * np.log10(power / residual)) if power > 0 and residual > 0 else None,
        "perfect_reconstruction": residual == 0 and power > 0,
        "zero_target": power == 0,
    }


def si_sdr(clean, estimate):
    s, y = np.asarray(clean, np.float64), np.asarray(estimate, np.float64)
    if s.shape != y.shape:
        raise ValueError("SI-SDR requires aligned samples")
    s, y = s - s.mean(), y - y.mean()
    if not s @ s > 0:
        return None
    projection = (y @ s) / (s @ s) * s
    p, e = projection @ projection, (y - projection) @ (y - projection)
    return float(10 * np.log10(p / e)) if p > 0 and e > 0 else None


def score_predictions(reference, hypothesis, config=None):
    config = config or {}
    result = {
        "wer": None,
        "der": None,
        "cpwer": None,
        "count_error": None,
        "count_exact": None,
        "snr_input_db": None,
        "snr_output_db": None,
        "si_sdr_db": None,
    }
    if reference is None:
        return result
    segments = reference.get("segments")
    transcript = reference.get("transcript")
    if transcript is None and segments is not None and all(s.get("text") is not None for s in segments):
        transcript = " ".join(s["text"] for s in sorted(segments, key=lambda s: s["start_s"]))
    if transcript is not None:
        result.update(word_counts(transcript, " ".join(s["text"] for s in hypothesis)))
    if segments is not None:
        result.update(
            diarization_counts(
                segments,
                hypothesis,
                config["duration_s"],
                config.get("collar", 0.25),
                config.get("skip_overlap", True),
            )
        )
        expected = len({s["speaker_id"] for s in segments})
        actual = len({s["speaker_id"] for s in hypothesis})
        result.update(count_error=abs(actual - expected), count_exact=actual == expected)
        if all(s.get("text") is not None for s in segments):
            result["cpwer"] = cpwer(segments, hypothesis)
    return result
