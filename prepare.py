"""Repack the three previously tested client artifacts for the public distribution hub."""
import argparse
import gzip
import io
import json
import tarfile
from pathlib import Path
from verify import BASE, PACKAGES, REPO, VERSION, verify

parser = argparse.ArgumentParser()
parser.add_argument("source", type=Path)
parser.add_argument("destination", type=Path)
parser.add_argument("version")
args = parser.parse_args()
if not VERSION.fullmatch(args.version):
    parser.error("Expected a stable version")
args.destination.mkdir(parents=False, exist_ok=False)
for name, files in PACKAGES.items():
    expected = BASE | files
    filename = f"{name}-{args.version}.tgz"
    with tarfile.open(args.source / filename, "r:gz") as input_archive:
        entries = {}
        for m in input_archive:
            if not m.isreg() or m.size > 2_000_000 or m.name in entries:
                raise ValueError("Unexpected input archive member")
            if m.name in expected:
                entries[m.name] = (m.mode, input_archive.extractfile(m).read())
            elif not (name == "screenshotmcp-sdk" and m.name in {p + ".map" for p in files}):
                raise ValueError("Unexpected non-client file in input archive")
        if entries.keys() != expected:
            raise ValueError("Missing client file")
        manifest = json.loads(entries["package/package.json"][1])
        manifest["repository"] = {"type": "git", "url": f"git+https://github.com/{REPO}.git"}
        manifest.pop("scripts", None)
        entries["package/package.json"] = (0o644, (json.dumps(manifest, indent=2) + "\n").encode())
    with (args.destination / filename).open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped, tarfile.open(fileobj=zipped, mode="w") as archive:
        for path, (mode, content) in sorted(entries.items()):
            info = tarfile.TarInfo(path)
            info.mode = mode & 0o755
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
verify(args.destination, args.version)
