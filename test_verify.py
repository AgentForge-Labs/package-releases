import contextlib
import io
import json
import tarfile
import tempfile
import unittest
from pathlib import Path
from verify import BASE, PACKAGES, REPO, verify


class ReleaseContract(unittest.TestCase):
    def check(self, extra=None, wrong_name=False, bad_repo=False, unsafe_member=False, omitted=False):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for name, entries in PACKAGES.items():
                with tarfile.open(directory / f"{name}-0.3.0.tgz", "w:gz") as archive:
                    for member in sorted(entries | BASE | ({extra} if extra else set())):
                        if omitted and member == "package/README.md":
                            continue
                        value = json.dumps({
                            "name": name if not wrong_name else "unexpected",
                            "version": "0.3.0",
                            "repository": {"type": "git", "url": f"git+https://github.com/{REPO if not bad_repo else 'wrong/repo'}.git"},
                            "publishConfig": {"access": "public", "registry": "https://registry.npmjs.org/"},
                        }).encode() if member.endswith("package.json") else b"client"
                        info = tarfile.TarInfo(member)
                        info.size = len(value)
                        if unsafe_member and member.endswith("README.md"):
                            info.type = tarfile.SYMTYPE
                            info.size = 0
                            info.linkname = "/etc/passwd"
                        archive.addfile(info, io.BytesIO(value))
            with contextlib.redirect_stdout(io.StringIO()):
                verify(directory, "0.3.0")

    def test_allowed_client_packages(self):
        self.check()

    def test_server_rejected(self):
        with self.assertRaises(ValueError):
            self.check(extra="package/server/index.js")

    def test_source_map_rejected(self):
        with self.assertRaises(ValueError):
            self.check(extra="package/dist/index.js.map")

    def test_symlink_rejected(self):
        with self.assertRaises(ValueError):
            self.check(unsafe_member=True)

    def test_missing_file_rejected(self):
        with self.assertRaises(ValueError):
            self.check(omitted=True)

    def test_incorrect_name_rejected(self):
        with self.assertRaises(ValueError):
            self.check(wrong_name=True)

    def test_wrong_repo_rejected(self):
        with self.assertRaises(ValueError):
            self.check(bad_repo=True)
