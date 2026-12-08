import contextlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from verify import BASE, PACKAGES, REPO, SDK, verify


class TelegramReleaseContract(unittest.TestCase):
    def fixtures(self, wrong_package=None, extra_path=None, map_directive=False):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for stem, required in PACKAGES.items():
                package = stem
                manifest = {
                    "name": wrong_package or package, "version": "0.2.2",
                    "license": "UNLICENSED",
                    "repository": {"type": "git", "url": f"git+https://github.com/{REPO}.git"},
                    "publishConfig": {"access": "public", "registry": "https://registry.npmjs.org/"},
                    "dependencies": {} if package == SDK else {SDK: "^0.2.2"},
                }
                with tarfile.open(directory / f"{stem}-0.2.2.tgz", "w:gz") as archive:
                    for member in sorted(required | BASE | ({extra_path} if extra_path else set())):
                        content = json.dumps(manifest).encode() if member.endswith("package.json") else (b"//# sourceMappingURL=foo.map" if map_directive else b"client")
                        info = tarfile.TarInfo(member)
                        info.size = len(content)
                        archive.addfile(info, io.BytesIO(content))
            with contextlib.redirect_stdout(io.StringIO()):
                verify(directory, "0.2.2")

    def test_only_telegram_clients(self):
        self.fixtures()

    def test_snapforge_identity_rejected_even_with_telegram_filename(self):
        with self.assertRaises(ValueError):
            self.fixtures(wrong_package="screenshotmcp-cli")

    def test_old_scope_rejected(self):
        with self.assertRaises(ValueError):
            self.fixtures(wrong_package="@agentforge/telegram-notifier")

    def test_server_rejected(self):
        with self.assertRaises(ValueError):
            self.fixtures(extra_path="package/server/index.js")

    def test_typescript_source_rejected(self):
        with self.assertRaises(ValueError):
            self.fixtures(extra_path="package/src/index.ts")

    def test_inline_source_map_link_rejected(self):
        with self.assertRaises(ValueError):
            self.fixtures(map_directive=True)
