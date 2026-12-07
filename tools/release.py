"""Prepare version-checked release assets and notes without publishing anything."""

import argparse
import hashlib
import re
from datetime import date
from pathlib import Path

from package import build, read_version


def release_notes(changelog: str, version: str) -> str:
    sections = re.split(r"(?m)^(## .*)$", changelog)
    matches = []
    for heading, body in zip(sections[1::2], sections[2::2], strict=True):
        if heading.startswith(f"## [{version}]"):
            match = re.fullmatch(
                rf"## \[{re.escape(version)}\] - (\d{{4}}-\d{{2}}-\d{{2}})", heading
            )
            if match is None:
                raise ValueError("Release heading must contain an ISO date")
            date.fromisoformat(match.group(1))
            if not re.search(r"(?m)^- \S", body):
                raise ValueError("Release notes must contain changes")
            matches.append(f"{heading}\n\n{body.strip()}\n")
    if len(matches) != 1:
        raise ValueError(f"Expected exactly one CHANGELOG section for {version}")
    return matches[0]


def prepare(root: Path, tag: str) -> Path:
    version = read_version(root)
    if tag != f"v{version}":
        raise ValueError(f"Tag {tag!r} does not match VERSION (v{version})")
    notes = release_notes((root / "CHANGELOG.md").read_text(encoding="utf-8"), version)
    archive = build(root)
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    (archive.parent / "SHA256SUMS.txt").write_text(
        f"{checksum}  {archive.name}\n", encoding="utf-8", newline="\n"
    )
    (archive.parent / "release-notes.md").write_text(notes, encoding="utf-8", newline="\n")
    return archive


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag", help="Existing release tag, for example v0.1.0")
    args = parser.parse_args()
    try:
        archive = prepare(Path(__file__).resolve().parents[1], args.tag)
    except ValueError as error:
        parser.error(str(error))
    print(archive)


if __name__ == "__main__":
    main()
