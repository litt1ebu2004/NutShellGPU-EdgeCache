"""Install NVIDIA headers and NVRTC into an isolated directory for WSL."""
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path


def fetch(name, version, dest):
    metadata = f"https://pypi.org/pypi/nvidia-cuda-{name}-cu12/{version}/json"
    with urllib.request.urlopen(metadata, timeout=30) as response:
        wheel = next(item for item in json.load(response)["urls"]
                     if "x86_64" in item["filename"] and "manylinux" in item["filename"])
    with tempfile.TemporaryFile() as output:
        with urllib.request.urlopen(wheel["url"], timeout=90) as stream:
            shutil.copyfileobj(stream, output)
        output.seek(0)
        digest = hashlib.sha256()
        for chunk in iter(lambda: output.read(1 << 20), b""):
            digest.update(chunk)
        if digest.hexdigest() != wheel["digests"]["sha256"]:
            raise ValueError("NVIDIA wheel digest mismatch")
        with zipfile.ZipFile(output) as archive:
            for member in archive.namelist():
                if member.startswith(f"nvidia/cuda_{name}/"):
                    archive.extract(member, dest)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    root.mkdir(exist_ok=True, parents=True)
    fetch("nvrtc", "12.8.93", root)
    fetch("runtime", "12.8.90", root)
