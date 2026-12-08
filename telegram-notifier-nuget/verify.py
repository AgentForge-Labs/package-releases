"""Verify an allowlisted client package and the NuGet-signed payload."""
import hashlib
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

PKG = "AgentForge.TelegramNotifier"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
CORE = re.compile(r"package/services/metadata/core-properties/[0-9a-f]{32}\.psmdcp")
REQUIRED = {f"{PKG}.nuspec", "README.md", "LICENSE", "[Content_Types].xml", "_rels/.rels",
            *(f"lib/{tfm}/{PKG}.dll" for tfm in ("net8.0", "netstandard2.0"))}
OPTIONAL = {f"lib/{tfm}/{PKG}.xml" for tfm in ("net8.0", "netstandard2.0")}


def payload(path, *, signed=False):
    with zipfile.ZipFile(path) as archive:
        members = archive.infolist()
        names = {m.filename for m in members}
        if len(names) != len(members) or not REQUIRED <= names:
            raise ValueError("Invalid or duplicate package members")
        metadata = {name for name in names if CORE.fullmatch(name)}
        signature = {".signature.p7s"} if signed else set()
        if len(metadata) != 1 or names - REQUIRED - OPTIONAL - metadata != signature:
            raise ValueError("Unexpected package member or signature")
        if sum(m.file_size for m in members) > 10_000_000:
            raise ValueError("Package expands beyond allowed size")
        root = ET.fromstring(archive.read(f"{PKG}.nuspec"))
        info = root.find("{*}metadata")
        if info is None or info.findtext("{*}id") != PKG:
            raise ValueError("Wrong NuGet package ID")
        version = info.findtext("{*}version")
        if not version or not VERSION.fullmatch(version):
            raise ValueError("Wrong NuGet version")
        return version, {n: hashlib.sha256(archive.read(n)).hexdigest() for n in names - signature}


def verify(path, version):
    if not VERSION.fullmatch(version):
        raise ValueError("Invalid version")
    path = Path(path)
    if path.name != f"{PKG}.{version}.nupkg" or not 0 < path.stat().st_size <= 5_000_000:
        raise ValueError("Unexpected package filename or size")
    expected = Path(__file__).with_name(f"{version}.sha256").read_text().strip()
    if not re.fullmatch(r"[a-f0-9]{64}", expected) or hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError("Package differs from approved binary")
    result = payload(path)
    if result[0] != version:
        raise ValueError("Artifact version mismatch")
    return result


if __name__ == "__main__":
    artifact, version, *registry = sys.argv[1:]
    verified = verify(artifact, version)
    if registry and payload(registry[0], signed=True) != verified:
        raise ValueError("Registry package differs from the verified release")
    print("VERIFIED_BINARY_NUGET=" + version)
