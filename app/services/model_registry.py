from pathlib import Path
import time


from speechlab.data.manifests import sha256
from speechlab.errors import SpeechLabError
from speechlab.models.kaldi_adapter import KaldiASR, REQUIRED_BUNDLE


class ModelRegistry:
    def __init__(self, config):
        self.config, self.cache = config, {}
        self.load_times = {}

    def readiness(self):
        base = Path(self.config.artifact_dir)
        result = {}
        for kind in ["dae", "speaker", "asr"]:
            required = REQUIRED_BUNDLE if kind == "asr" else ["inference.pt", "training_manifest.json"]
            missing = [str(base / kind / p) for p in required if not (base / kind / p).is_file()]
            if kind == "asr":
                binaries = [
                    "gmmbin/gmm-latgen-faster",
                    "featbin/compute-mfcc-feats",
                    "latbin/lattice-best-path",
                ]
                missing += [
                    str(Path(self.config.kaldi.root) / "src" / p)
                    for p in binaries
                    if not (Path(self.config.kaldi.root) / "src" / p).is_file()
                ]
            result[kind] = {"ready": not missing, "missing": missing}
        result["llm"] = {"ready": False, "disabled": True}
        return result

    def versions(self):
        result = {}
        for kind in ["dae", "speaker", "asr"]:
            path = Path(self.config.artifact_dir) / kind / ("final.mdl" if kind == "asr" else "inference.pt")
            result[kind] = sha256(path) if path.is_file() else None
        return result

    def get(self, kind):
        if kind in self.cache:
            return self.cache[kind]
        status = self.readiness()[kind]
        if not status["ready"]:
            raise SpeechLabError(
                "MODEL_NOT_READY",
                f"{kind} artifacts unavailable; see /api/health and training instructions",
                503,
            )
        base = Path(self.config.artifact_dir) / kind
        began = time.perf_counter()
        if kind == "asr":
            model = KaldiASR(base, self.config.kaldi.root)
        else:
            import torch
            from speechlab.models.dae import DenoisingAutoencoder
            from speechlab.models.speaker import SpeakerEncoder

            # Only trusted locally generated tensors. No arbitrary pickled classes are permitted.
            checkpoint = torch.load(base / "inference.pt", map_location="cpu", weights_only=True)
            if checkpoint.get("kind") != kind or not checkpoint.get("dataset_hash"):
                raise SpeechLabError("INVALID_MODEL", f"Invalid {kind} training provenance", 503)
            model = DenoisingAutoencoder() if kind == "dae" else SpeakerEncoder()
            model.load_state_dict(checkpoint["model"], strict=True)
            model.eval()
        self.cache[kind] = model
        self.load_times[kind] = time.perf_counter() - began
        return model
