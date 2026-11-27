import numpy as np
import pytest
import sys

from speechlab.audio.io import AudioRecord


@pytest.fixture(autouse=True)
def limited_threads():
    if "torch" in sys.modules:
        sys.modules["torch"].set_num_threads(2)


@pytest.fixture
def tone():
    t = np.arange(32000) / 16000
    return AudioRecord(0.2 * np.sin(2 * np.pi * 440 * t))
