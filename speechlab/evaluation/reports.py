import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


def paired_bootstrap(frame, metric="wer", replicates=1000, seed=42):
    good = frame[frame.status == "completed"]
    pivot = good.pivot_table(index="recording_id", columns="branch", values=metric, aggfunc="first").dropna()
    if not {"raw", "dae"} <= set(pivot.columns) or len(pivot) < 2:
        return {"pairs": 0, "mean_difference_pp": None, "ci95_pp": None}
    differences = (pivot.raw - pivot.dae).to_numpy() * 100
    rng = np.random.default_rng(seed)
    samples = np.array(
        [rng.choice(differences, len(differences), replace=True).mean() for _ in range(replicates)]
    )
    return {
        "pairs": len(differences),
        "mean_difference_pp": float(differences.mean()),
        "ci95_pp": np.quantile(samples, [0.025, 0.975]).tolist(),
        "seed": seed,
        "replicates": replicates,
    }


def make_report(output, rows, failures, config):
    output = Path(output)
    frame = pd.DataFrame(rows)
    frame.to_csv(output / "per_recording.csv", index=False)
    (output / "failures.json").write_text(json.dumps(failures, indent=2))
    aggregates = []
    intervals = {}
    if len(frame):
        good = frame[frame.status == "completed"]
        keys = ["experiment_id", "condition", "oracle_turns", "branch"]
        for group, data in good.groupby(keys, dropna=False):
            row = dict(zip(keys, group))
            n = data.wer_N.sum(min_count=1)
            total = data.der_ref_seconds.sum(min_count=1)
            row.update(
                recordings=len(data),
                wer=(data.wer_S.sum() + data.wer_D.sum() + data.wer_I.sum()) / n if n > 0 else None,
                der=(data.der_miss.sum() + data.der_fa.sum() + data.der_conf.sum()) / total
                if total > 0
                else None,
                wer_N=n,
                der_ref_seconds=total,
                count_mae=data.count_error.mean(),
                count_exact=data.count_exact.mean(),
                mean_rtf=data.rtf.mean(),
                mean_snr_out=data.snr_output_db.mean(),
            )
            aggregates.append(row)
        for group, data in frame.groupby(["experiment_id", "condition", "oracle_turns"], dropna=False):
            intervals[str(group)] = {
                m: paired_bootstrap(data, m, config.benchmark.bootstrap_replicates, config.seed)
                for m in ["wer", "der"]
            }
        figures = output / "figures"
        figures.mkdir(exist_ok=True)
        for metric in ["wer", "der"]:
            selected = good[(good.experiment_id == "E1") & (~good.oracle_turns) & good[metric].notna()]
            if len(selected):
                fig, ax = plt.subplots()
                for (branch, noise), data in selected.groupby(["branch", "noise_id"]):
                    by = data.groupby("target_snr_db")[metric]
                    means, errors = [], []
                    rng = np.random.default_rng(config.seed)
                    for snr, values in by:
                        values = values.to_numpy() * 100
                        samples = [
                            rng.choice(values, len(values), replace=True).mean()
                            for _ in range(config.benchmark.bootstrap_replicates)
                        ]
                        center = values.mean()
                        low, high = np.quantile(samples, [0.025, 0.975])
                        means.append((snr, center))
                        errors.append([max(0, center - low), max(0, high - center)])
                    x, y = np.array(means).T
                    ax.errorbar(x, y, yerr=np.array(errors).T, label=f"{branch}/{noise}", marker="o")
                ax.set(
                    xlabel="Acoustic SNR (dB)",
                    ylabel=f"{metric.upper()} (%) · mean recording rate ± bootstrap 95%",
                )
                ax.legend(fontsize=7)
                fig.savefig(figures / f"{metric}_snr.png", bbox_inches="tight")
                plt.close(fig)
        if len(good):
            good.groupby("branch").rtf.mean().plot.bar(ylabel="Mean real-time factor")
            plt.tight_layout()
            plt.savefig(figures / "runtime.png")
            plt.close()
    pd.DataFrame(aggregates).to_csv(output / "aggregate.csv", index=False)
    (output / "paired_confidence_intervals.json").write_text(json.dumps(intervals, indent=2, allow_nan=False))
    report = [
        "# Actual experiment report",
        f"Profile: {config.profile}. Seed: {config.seed}.",
        f"Recorded branch attempts: {len(rows)}. Failures: {len(failures)}.",
        "WER: lowercase, Unicode punctuation removed except apostrophes; no number expansion. DER: pyannote.metrics, 0.25 s collar and overlap excluded for primary; strict 0 s with overlap included for E8.",
        "Aggregate WER/DER use summed error counts and denominators. Confidence intervals resample paired recording IDs; unpaired/failed branches are reported separately. Plotted bands are per-recording bootstrap intervals.",
        "Predicted turns and oracle-turn ablations are separate. Identical frozen models decode each enhancement branch. Reference transcripts are never provided to recognition.",
        "No numerical result is generated for an unexecuted or failed condition. Inspect failures.json and model/data hashes before interpreting any trend.",
        "## Aggregate measured values",
        pd.DataFrame(aggregates).to_string(index=False)
        if aggregates
        else "No successful measured model conditions.",
        "## Paired raw − DAE differences (percentage points)",
        json.dumps(intervals, indent=2),
        "## Limitations",
        "Small-data smoke training does not establish conversational accuracy. Anonymous labels are local. Overlapping speech is unsupported. A negative enhancement effect is a valid finding.",
    ]
    (output / "report.md").write_text("\n\n".join(report), encoding="utf-8")


def save_spectrogram(audio, path):
    from scipy.signal import stft

    _, _, spectrum = stft(
        audio.samples,
        fs=audio.sample_rate,
        window="hann",
        nperseg=512,
        noverlap=384,
        boundary="zeros",
        padded=False,
    )
    magnitude = np.abs(spectrum)
    db = 20 * np.log10(np.maximum(magnitude, 1e-5))
    fig, ax = plt.subplots(figsize=(10, 2.4))
    image = ax.imshow(
        db,
        origin="lower",
        aspect="auto",
        extent=[0, audio.duration_s, 0, audio.sample_rate / 2],
        vmin=-80,
        vmax=0,
        cmap="magma",
    )
    ax.set(xlabel="Time (s)", ylabel="Frequency (Hz)")
    fig.colorbar(image, ax=ax, label="dB re amplitude 1 (common scale)")
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)
