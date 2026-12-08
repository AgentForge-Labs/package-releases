import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location("nuget_verify", Path(__file__).with_name("verify.py"))
target = importlib.util.module_from_spec(spec)
spec.loader.exec_module(target)


class PackageBoundary(unittest.TestCase):
    def make(self, path, *, extra=None, signed=False, package=target.PKG):
        with zipfile.ZipFile(path, "w") as archive:
            for name in sorted(target.REQUIRED):
                archive.writestr(name, f"<package><metadata><id>{package}</id><version>0.2.0</version></metadata></package>"
                                 if name.endswith(".nuspec") else "fixture")
            archive.writestr("package/services/metadata/core-properties/" + "a" * 32 + ".psmdcp", "fixture")
            if extra:
                archive.writestr(extra, "not allowed")
            if signed:
                archive.writestr(".signature.p7s", "test signature entry")

    def test_signed_registry_payload_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            unsigned, signed = Path(tmp) / "unsigned.nupkg", Path(tmp) / "signed.nupkg"
            self.make(unsigned)
            self.make(signed, signed=True)
            self.assertEqual(target.payload(unsigned), target.payload(signed, signed=True))
            with self.assertRaises(ValueError):
                target.payload(signed)

    def test_raw_source_and_symbols_rejected(self):
        for entry in ("src/client.cs", "lib/net8.0/client.pdb", "lib/net8.0/extra.dll"):
            with self.subTest(entry=entry), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "package.nupkg"
                self.make(path, extra=entry)
                with self.assertRaises(ValueError):
                    target.payload(path)

    def test_wrong_package_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "package.nupkg"
            self.make(path, package="AgentForge.SnapForge")
            with self.assertRaises(ValueError):
                target.payload(path)

    def test_tag_isolated_and_owner_approval_before_oidc(self):
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github/workflows/telegram-notifier-nuget.yml").read_text()
        self.assertIn("refs/tags/telegram-notifier-dotnet-v", workflow)
        self.assertNotIn("refs/tags/telegram-notifier-v", workflow)
        self.assertNotIn("refs/tags/snapforge-v", workflow)
        self.assertLess(workflow.index("can_admins_bypass"), workflow.index("uses: NuGet/login"))
        self.assertIn("--no-symbols", workflow)
        self.assertNotIn("--skip-duplicate", workflow)
