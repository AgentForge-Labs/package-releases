"""Verify the SnapForge public npm release contract without extracting or running package code."""
import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path

REPO = "AgentForge-Labs/package-releases"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
PACKAGES = {
    "screenshotmcp-cli": {"package/bin/site-screenshot.mjs"},
    "screenshotmcp-sdk": {f"package/dist/{base}.{ext}" for base in ("index", "generated/contract") for ext in ("js", "d.ts")},
    "screenshotmcp-mcp": {"package/server.json"} | {f"package/dist/{base}.{ext}" for base in ("index", "generated/contract") for ext in ("js", "d.ts")},
}
BASE = {"package/package.json", "package/README.md"}


def verify(directory, version):
    if not VERSION.fullmatch(version):
        raise ValueError("Expected a stable version")
    expected = {f"{name}-{version}.tgz" for name in PACKAGES}
    if {p.name for p in directory.iterdir()} != expected:
        raise ValueError("Incorrect package set")
    for name, files in PACKAGES.items():
        path = directory / f"{name}-{version}.tgz"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 10_000_000:
            raise ValueError("Unexpected archive")
        with tarfile.open(path, "r:gz") as archive:
            seen = set()
            for item in archive:
                if not item.isreg() or item.name not in BASE | files or item.name in seen or item.size > 2_000_000:
                    raise ValueError(f"{name}: unexpected or invalid archive member")
                seen.add(item.name)
            if seen != BASE | files:
                raise ValueError(f"{name}: missing archive members")
            manifest = json.load(archive.extractfile("package/package.json"))
            if (manifest.get("name") != name or manifest.get("version") != version or
                manifest.get("private") or manifest.get("repository") != {"type": "git", "url": f"git+https://github.com/{REPO}.git"} or
                manifest.get("publishConfig") != {"access": "public", "registry": "https://registry.npmjs.org/"}):
                raise ValueError(f"{name}: unsafe manifest")
            print(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    verify(args.directory, args.version)
