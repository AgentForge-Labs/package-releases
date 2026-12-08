"""Read-only native smoke for the exact standalone release attachments."""
import hashlib
import io
import json
import os
import platform
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import zipfile

REPO = "AgentForge-Labs/package-releases"
RELEASE_ID = 473542920
TAG = "telegram-notifier-cli-v0.2.0"
VERSION = "0.2.0"
SOURCE_SHA = "fe5e867afc690895d00c30b1d9576cb348d29791"


def gh_api(*args):
    return subprocess.check_output(["gh", "api", *args], timeout=80)


def digest(blob):
    return "sha256:" + hashlib.sha256(blob).hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def executable(blob, system):
    out_name = "telegram-notifier.exe" if system == "windows" else "telegram-notifier"
    if system == "windows":
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            items = archive.infolist()
            require(len(items) == 1 and items[0].filename == out_name and not items[0].is_dir()
                    and items[0].file_size <= 16_000_000, "unexpected ZIP entries")
            return out_name, archive.read(items[0])
    with tarfile.open(fileobj=io.BytesIO(blob), mode="r:gz") as archive:
        item = archive.next()
        require(item and item.isfile() and item.name == out_name and item.size <= 16_000_000,
                "unexpected tar entry")
        binary = archive.extractfile(item).read()
        require(archive.next() is None, "additional tar entries")
        return out_name, binary


def main():
    system, arch = sys.argv[1:]
    detected_arch = {"x86_64": "amd64", "amd64": "amd64", "arm64": "arm64", "aarch64": "arm64"}
    native_machine = os.environ.get("PROCESSOR_ARCHITEW6432", platform.machine()) if system == "windows" else platform.machine()
    require(platform.system().lower() == system and detected_arch.get(native_machine.lower()) == arch,
            "runner is not native to this artifact")
    pinned = {name: checksum for checksum, name in
              (line.split() for line in Path(__file__).with_name("v0.2.0.sha256").read_text().splitlines())}
    path = f"repos/{REPO}/releases"
    release = json.loads(gh_api(f"{path}/{RELEASE_ID}"))
    require(release["id"] == RELEASE_ID and release["tag_name"] == TAG, "unexpected release")
    assets = {asset["name"]: asset for asset in release["assets"]}
    require(len(assets) == len(release["assets"]) == 7 and set(assets) == set(pinned),
            "unexpected release asset set")
    require(all(asset["digest"] == pinned[name] and asset["state"] == "uploaded"
                for name, asset in assets.items()), "a released asset changed")
    ext = "zip" if system == "windows" else "tar.gz"
    name = f"telegram-notifier_{VERSION}_{system}_{arch}.{ext}"
    asset = assets[name]
    blob = gh_api(f"{path}/assets/{asset['id']}", "-H", "Accept: application/octet-stream")
    require(len(blob) == asset["size"] and digest(blob) == pinned[name], "download did not match the reviewed bytes")
    binary_name, binary = executable(blob, system)
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        launcher = home / binary_name
        launcher.write_bytes(binary)
        launcher.chmod(0o755)
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("TELEGRAM_NOTIFIER", "GITHUB_", "GH_", "ACTIONS_"))}
        env.update(HOME=tmp, USERPROFILE=tmp, XDG_CONFIG_HOME=tmp, APPDATA=tmp,
                   TELEGRAM_NOTIFIER_CREDENTIAL_FILE=str(home / "no-credentials.json"))
        def run(*args):
            return subprocess.run([str(launcher), *args], text=True, capture_output=True,
                                  cwd=tmp, env=env, timeout=15, check=False)
        version = run("version")
        require(version.returncode == 0 and
                version.stdout.strip() == f"telegram-notifier {VERSION} ({SOURCE_SHA})", "incorrect CLI version")
        status = run("auth", "status")
        require(status.returncode == 0 and not json.loads(status.stdout)["authenticated"], "unexpected session")
        operations = (("inbox",), ("notify","--text","fixture"),
                      ("reply","--event-id","fixture","--text","fixture"),
                      ("download","--event-id","fixture","--output","must-not-exist"))
        for op in operations:
            result = run(*op)
            require(result.returncode == 1 and "authentication required" in result.stderr, f"account gate failed: {op[0]}")
        require(not (home / "must-not-exist").exists(), "unexpected output")
    print(f"{system}/{arch}: exact release attachment, native version and four account gates verified")


if __name__ == "__main__":
    main()
