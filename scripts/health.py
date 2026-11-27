import json
import platform
import shutil
from importlib.metadata import distributions

import psutil
import torch

from app.services.model_registry import ModelRegistry
from speechlab.config import load_config


def main():
    result = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_logical": psutil.cpu_count(),
        "memory_bytes": psutil.virtual_memory().total,
        "disk_free_bytes": shutil.disk_usage(".").free,
        "torch": torch.__version__,
        "cuda_available": torch.cuda.is_available(),
        "executables": {name: shutil.which(name) for name in ["ffmpeg", "ffprobe", "git", "gcc", "gfortran"]},
        "packages": {d.metadata["Name"]: d.version for d in distributions()},
        "models": ModelRegistry(load_config()).readiness(),
    }
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
