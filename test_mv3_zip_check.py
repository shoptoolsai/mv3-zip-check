import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


class PackageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "extension.zip"

    def package(self, files=(), **fields):
        manifest = {"manifest_version": 3, "name": "Example", "version": "1.0"}
        with ZipFile(self.path, "w") as archive:
            archive.writestr("manifest.json", json.dumps({**manifest, **fields}))
            for name in files:
                archive.writestr(name, b"test")

    def check(self, code, *messages):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("mv3_zip_check.py")), str(self.path)],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        for message in messages:
            self.assertIn(message, result.stderr if code else result.stdout)

    def test_complete_package(self):
        self.package(
            ["sw.js", "ui/popup.html", "icon.png", "page.js", "style.css"],
            version="0.1.0.65535",
            background={"service_worker": "sw.js"},
            action={"default_popup": "./ui/popup.html", "default_icon": "icon.png"},
            icons={"16": "icon.png"},
            content_scripts=[{"matches": ["<all_urls>"], "js": ["/page.js"], "css": ["style.css"]}],
        )
        self.check(0, "OK")

    def test_reports_multiple_missing_files_and_case_mismatches(self):
        self.package(
            ["Popup.html"], action={"default_popup": "popup.html", "default_icon": {"32": "a.png"}},
            icons={"16": "b.png"}, background={"service_worker": "worker.js"},
            content_scripts=[{"js": ["add.js"], "css": ["add.css"]}],
        )
        self.check(1, "popup.html", "a.png", "b.png", "worker.js", "add.js", "add.css")

    def test_nested_manifest(self):
        with ZipFile(self.path, "w") as archive:
            archive.writestr("dist/manifest.json", "{}")
        self.check(1, "manifest.json", "root")

    def test_version_and_name(self):
        self.package(manifest_version=2, name="")
        self.check(1, "manifest_version", "name")
        self.package(manifest_version=3.0)
        self.check(1, "manifest_version")
        for version in ("0", "0.0", "1.2.3.4.5", "01.2", "65536", "1.beta", 1):
            with self.subTest(version=version):
                self.package(version=version)
                self.check(1, "version")

    def test_invalid_input(self):
        self.path.write_bytes(b"not a zip")
        self.check(1, "ZIP")
        with ZipFile(self.path, "w") as archive:
            archive.writestr("manifest.json", "{")
        self.check(1, "manifest.json")
        self.package(content_scripts=[{"js": "page.js"}])
        self.check(1, "content_scripts[0].js")

    def test_non_json_number(self):
        self.package(description=float("nan"))
        self.check(1, "manifest.json")

    def test_corrupt_compressed_manifest(self):
        with ZipFile(self.path, "w", compression=ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", "{}")
        data = bytearray(self.path.read_bytes())
        # Mark the first DEFLATE block as reserved so the decoder rejects it.
        data[30 + len("manifest.json")] |= 0b110
        self.path.write_bytes(data)
        self.check(1, "ZIP")
