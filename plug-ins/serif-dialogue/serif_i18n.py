"""Small UI dictionary; unknown locales and keys fall back to Japanese."""

import json
import os
from pathlib import Path


def _language() -> str:
    import locale

    language = os.environ.get("LANGUAGE") or os.environ.get("LC_ALL") or os.environ.get("LANG")
    language = language or (locale.getlocale()[0] or "ja")
    return language.split(":")[0].replace("-", "_").split("_")[0].lower()


_root = Path(__file__).parent / "locale"
_fallback: dict[str, str] = json.loads((_root / "ja.json").read_text(encoding="utf-8"))
_path = _root / f"{_language()}.json"
_messages: dict[str, str] = json.loads(_path.read_text(encoding="utf-8")) if _path.is_file() else {}


def tr(message_key: str, **values: object) -> str:
    return _messages.get(message_key, _fallback.get(message_key, message_key)).format(**values)
