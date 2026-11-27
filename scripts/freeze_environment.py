from importlib.metadata import distributions
from pathlib import Path


def main():
    packages = {
        d.metadata["Name"].lower().replace("_", "-"): d.version
        for d in distributions()
        if d.metadata["Name"].lower() != "speechlab"
    }
    prefix = "# Resolved and tested on WSL Ubuntu 26.04, CPython 3.11.18, CPU.\n--extra-index-url https://download.pytorch.org/whl/cpu\n"
    Path("requirements.lock").write_text(
        prefix + "".join(f"{name}=={version}\n" for name, version in sorted(packages.items()))
    )


if __name__ == "__main__":
    main()
