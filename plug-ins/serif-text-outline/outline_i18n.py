"""UI dictionary for the independently installable outline plug-in."""

import json
import locale
import os
from pathlib import Path

_messages = json.loads((Path(__file__).parent / "messages.json").read_text(encoding="utf-8"))
_locale = (
    os.environ.get("LANGUAGE")
    or os.environ.get("LC_ALL")
    or os.environ.get("LANG")
    or locale.getlocale()[0]
    or "ja"
)
_language = _locale.split(":")[0].replace("-", "_").split("_")[0].lower()


def tr(key: str, **values: object) -> str:
    return _messages.get(_language, _messages["ja"]).get(key, _messages["ja"][key]).format(**values)
