"""Fail closed unless a release contains exactly the three hosted Telegram clients."""
import argparse
import hashlib
import json
import re
import tarfile
from pathlib import Path

REPO = "AgentForge-Labs/package-releases"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SCOPE = "@agentforge/"
SDK = SCOPE + "telegram-notifier"
BASE = {"package/package.json", "package/README.md", "package/LICENSE"}
ENTRIES = {
    "agentforge-telegram-notifier": ("index", "node-auth"),
    "agentforge-telegram-notifier-cli": ("cli",),
    "agentforge-telegram-notifier-mcp": ("index", "stdio"),
}
PACKAGES = {stem: {f"package/dist/{base}.{ext}" for base in modules for ext in ("js", "d.ts")}
            for stem, modules in ENTRIES.items()}


def verify(directory, version):
    if not VERSION.fullmatch(version):
        raise ValueError("Expected stable version")
    if {p.name for p in directory.iterdir()} != {f"{x}-{version}.tgz" for x in PACKAGES}:
        raise ValueError("Unexpected release archive set")
    for stem, required in PACKAGES.items():
        path = directory / f"{stem}-{version}.tgz"
        if path.is_symlink() or not path.is_file() or path.stat().st_size > 10_000_000:
            raise ValueError("Unexpected archive")
        with tarfile.open(path, "r:gz") as archive:
            members = {}
            for item in archive:
                if not item.isreg() or item.name not in BASE | required or item.name in members or item.size > 2_000_000:
                    raise ValueError(f"{stem}: invalid archive member")
                members[item.name] = archive.extractfile(item).read()
            if members.keys() != BASE | required:
                raise ValueError(f"{stem}: missing archive members")
            manifest = json.loads(members["package/package.json"])
            name = SCOPE + stem.removeprefix("agentforge-")
            expected_deps = {} if name == SDK else {SDK: "^" + version}
            if (manifest.get("name") != name or manifest.get("version") != version or
                manifest.get("license") != "UNLICENSED" or manifest.get("private") or
                manifest.get("repository") != {"type": "git", "url": f"git+https://github.com/{REPO}.git"} or
                manifest.get("publishConfig") != {"access": "public", "registry": "https://registry.npmjs.org/"} or
                manifest.get("dependencies", {}) != expected_deps or "scripts" in manifest):
                raise ValueError(f"{stem}: invalid package identity or manifest")
            for content in members.values():
                if b"sourceMappingURL=" in content or b"telegram-notifier-public_commercial" in content:
                    raise ValueError(f"{stem}: private repo reference or source map")
        print(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("version")
    args = parser.parse_args()
    verify(args.directory, args.version)
