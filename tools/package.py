"""Build an installable ZIP using only Python's standard library."""

import zipfile
from pathlib import Path


def build(root: Path) -> Path:
    target = root / "dist" / "gimp-serif-plugins.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted((root / "plug-ins").rglob("*")):
            if not path.is_file() or path.suffix not in (".py", ".json"):
                continue
            relative = path.relative_to(root / "plug-ins").as_posix()
            entry = zipfile.ZipInfo(relative)
            entry.create_system = 3
            mode = 0o100755 if path.stem == path.parent.name else 0o100644
            entry.external_attr = mode << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, path.read_bytes())
        for name in (
            "README.md",
            "LICENSE",
            "CHANGELOG.md",
            "verification.md",
            "how-to-update.md",
            "findings.md",
            "SUPPORT.md",
            "SECURITY.md",
            "CONTRIBUTING.md",
            "CODE_OF_CONDUCT.md",
            "docs/requirements.md",
        ):
            archive.write(root / name, name)
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        names = archive.namelist()
        for plugin in ("serif-dialogue", "serif-text-outline"):
            assert f"{plugin}/{plugin}.py" in names
    return target


if __name__ == "__main__":
    print(build(Path(__file__).resolve().parents[1]))
