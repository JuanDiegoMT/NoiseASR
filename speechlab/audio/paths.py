import os
import re
from pathlib import Path


def linux_audio_path(value):
    value = str(value)
    if re.match(r"^[A-Za-z]:[\\/]", value):
        return "/mnt/" + value[0].lower() + "/" + value[3:].replace("\\", "/")
    return value


def local_audio_path(value):
    value = str(value)
    if os.name == "nt" and re.match(r"^/mnt/[A-Za-z]/", value):
        value = value[5].upper() + ":/" + value[7:]
    elif os.name != "nt":
        value = linux_audio_path(value)
    return Path(value)
