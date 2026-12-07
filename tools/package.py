"""Build an installable ZIP using only Python's standard library."""

import json
import re
import zipfile
from pathlib import Path


def read_version(root: Path) -> str:
    version = (root / "VERSION").read_text(encoding="utf-8").strip()
    if not re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        raise ValueError("VERSION must contain a stable major.minor.patch version")
    return version


def verify(target: Path, root: Path) -> None:
    with zipfile.ZipFile(target) as archive:
        if archive.testzip() is not None:
            raise ValueError("ZIP integrity check failed")
        for plugin in ("serif-dialogue", "serif-text-outline"):
            entry = archive.getinfo(f"{plugin}/{plugin}.py")
            if (entry.external_attr >> 16) & 0o111 != 0o111:
                raise ValueError(f"Missing executable permissions: {entry.filename}")
        for path in (root / "plug-ins").rglob("*"):
            if path.is_file() and path.suffix in (".py", ".json"):
                name = path.relative_to(root / "plug-ins").as_posix()
                if archive.read(name) != path.read_text(encoding="utf-8").encode("utf-8"):
                    raise ValueError(f"ZIP content differs from source: {name}")
                if path.suffix == ".json":
                    json.loads(archive.read(name))
        if archive.read("VERSION").decode("utf-8").strip() != read_version(root):
            raise ValueError("ZIP version differs from VERSION")


def build(root: Path) -> Path:
    target = root / "dist" / f"gimp-serif-plugins-{read_version(root)}.zip"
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
            archive.writestr(entry, path.read_text(encoding="utf-8").encode("utf-8"))
        for name in (
            "README.md",
            "VERSION",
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
            entry = zipfile.ZipInfo(name)
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            entry.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(entry, (root / name).read_text(encoding="utf-8").encode("utf-8"))
    verify(target, root)
    return target


if __name__ == "__main__":
    print(build(Path(__file__).resolve().parents[1]))
