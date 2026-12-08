"""Prepare the built, licensed Telegram npm clients without shipping sources or maps."""
import argparse
import gzip
import io
import json
import re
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
for stem, files in PACKAGES.items():
    expected = BASE | files
    filename = f"{stem}-{args.version}.tgz"
    entries = {}
    seen = set()
    with tarfile.open(args.source / filename, "r:gz") as source:
        for m in source:
            if not m.isreg() or m.size > 2_000_000 or m.name in seen:
                raise ValueError("Unexpected input archive member")
            seen.add(m.name)
            if m.name in expected:
                data = source.extractfile(m).read()
                if m.name in files:
                    data = re.sub(rb"(?m)^//[#@] sourceMappingURL=.*(?:\r?\n|$)", b"", data)
                data = data.replace(b'@agentforge/telegram-notifier', b'agentforge-telegram-notifier')
                entries[m.name] = (m.mode, data)
            elif m.name not in {p + ".map" for p in files}:
                raise ValueError("Unexpected non-client file in input archive")
    if entries.keys() != expected:
        raise ValueError("Missing client file")
    manifest = json.loads(entries["package/package.json"][1])
    manifest["repository"] = {"type": "git", "url": f"git+https://github.com/{REPO}.git"}
    manifest["homepage"] = "https://relay.web-tasarimci.com"
    manifest.pop("scripts", None)
    manifest.pop("devDependencies", None)
    entries["package/package.json"] = (0o644, (json.dumps(manifest, indent=2) + "\n").encode())
    readme = entries["package/README.md"][1].decode().split("## Created JSR source archive", 1)[0]
    readme = "\n".join(line for line in readme.splitlines()
                       if "monorepo" not in line and "jsr" not in line.lower())
    if stem == "agentforge-telegram-notifier":
        readme = readme.replace("# agentforge-telegram-notifier\n", "# agentforge-telegram-notifier\n\nJavaScript SDK for the hosted Telegram Notifier API.\n", 1)
    entries["package/README.md"] = (0o644, (readme.strip() + "\n").encode())
    with (args.destination / filename).open("wb") as raw, gzip.GzipFile(filename="", fileobj=raw, mode="wb", mtime=0) as zipped, tarfile.open(fileobj=zipped, mode="w") as archive:
        for path, (mode, content) in sorted(entries.items()):
            info = tarfile.TarInfo(path)
            info.mode = mode & 0o755
            info.size = len(content)
            archive.addfile(info, io.BytesIO(content))
verify(args.destination, args.version)
