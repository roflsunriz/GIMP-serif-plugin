import hashlib
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from package import build, read_version, verify
from release import prepare, release_notes


class ReleaseTests(unittest.TestCase):
    def test_notes_only_include_requested_version(self):
        changelog = (
            "# 変更履歴\n\n## [Unreleased]\n\n- 次回\n\n"
            "## [0.1.0] - 2026-12-07\n\n### Added\n\n- 初回配布\n\n"
            "## [0.0.1] - 2026-12-01\n\n- 以前\n"
        )
        self.assertEqual(
            release_notes(changelog, "0.1.0"),
            "## [0.1.0] - 2026-12-07\n\n### Added\n\n- 初回配布\n",
        )

    def test_missing_empty_duplicate_and_invalid_date_fail(self):
        for changelog in (
            "## [Unreleased]\n- 未公開\n",
            "## [0.1.0] - 2026-12-07\n### Added\n",
            "## [0.1.0] - 2026-12-07\n- a\n## [0.1.0] - 2026-12-07\n- b\n",
            "## [0.1.0] - 2026-02-30\n- a\n",
            "## [0.1.0]\n- a\n",
        ):
            with self.subTest(changelog=changelog), self.assertRaises(ValueError):
                release_notes(changelog, "0.1.0")

    def test_wrong_tag_fails_before_creating_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "VERSION").write_text("0.1.0\n", encoding="utf-8")
            for tag in ("v0.2.0", "0.1.0", "v0.1.0-rc.1", "v0.1.0/../../other"):
                with self.subTest(tag=tag), self.assertRaises(ValueError):
                    prepare(root, tag)
            self.assertFalse((root / "dist").exists())

    def test_invalid_version_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for version in ("", "01.0.0", "../0.1.0", "0.1", "0.1.0\nother"):
                (root / "VERSION").write_text(version, encoding="utf-8")
                with self.subTest(version=version), self.assertRaises(ValueError):
                    read_version(root)

    def test_release_archive_checksum_contents_and_reproducibility(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            shutil.copytree(
                ROOT,
                root,
                ignore=shutil.ignore_patterns(
                    ".git", ".artifacts", "dist", "__pycache__", ".ruff_cache", "COMMON-AGENTS.md"
                ),
            )
            version = read_version(root)
            archive = prepare(root, f"v{version}")
            original = archive.read_bytes()
            self.assertEqual(build(root).read_bytes(), original)
            checksum, filename = (archive.parent / "SHA256SUMS.txt").read_text().split()
            self.assertEqual(filename, archive.name)
            self.assertEqual(checksum, hashlib.sha256(original).hexdigest())
            # A Windows checkout must produce the same assets as an LF checkout.
            source = root / "plug-ins" / "serif-dialogue" / "serif_core.py"
            source.write_bytes(source.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
            self.assertEqual(build(root).read_bytes(), original)
            with zipfile.ZipFile(archive) as package:
                self.assertIn("serif-dialogue/locale/ja.json", package.namelist())
                self.assertIn("serif-text-outline/messages.json", package.namelist())
                self.assertIn("LICENSE", package.namelist())
                self.assertFalse(any("__pycache__" in name for name in package.namelist()))
            self.assertIn(
                f"## [{version}]", (archive.parent / "release-notes.md").read_text(encoding="utf-8")
            )
            # Missing a runtime dependency must make verification fail.
            with zipfile.ZipFile(archive) as package:
                entries = [(entry, package.read(entry)) for entry in package.infolist()]
            with zipfile.ZipFile(archive, "w") as package:
                for entry, data in entries:
                    if entry.filename != "serif-dialogue/locale/ja.json":
                        package.writestr(entry, data)
            with self.assertRaises(KeyError):
                verify(archive, root)


if __name__ == "__main__":
    unittest.main()
