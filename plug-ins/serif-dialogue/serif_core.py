"""Geometry and input checks, independent of GIMP."""

import math
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass


class LayoutError(ValueError):
    """A localized error key with formatting arguments."""

    def __init__(self, key: str, **values: object) -> None:
        super().__init__(key)
        self.key = key
        self.values = values


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int


@dataclass(frozen=True)
class Layout:
    body: Rect
    name: Rect
    body_text: tuple[int, int]
    name_text: tuple[int, int]


def rounded_radius(width: int, height: int, percent: float) -> float:
    """100% is a capsule; 0% is a square corner."""
    return min(width, height) * percent / 200.0


def panel_size(
    text_size: tuple[int, int],
    padding: int,
    outline: int,
    width: int = 0,
    height: int = 0,
    top_extra: int = 0,
    min_width: int = 0,
) -> tuple[int, int]:
    required_w = max(text_size[0] + 2 * (padding + outline), min_width)
    required_h = text_size[1] + 2 * (padding + outline) + top_extra
    if (width and width < required_w) or (height and height < required_h):
        raise LayoutError("error.panel_small", width=required_w, height=required_h)
    return width or required_w, height or required_h


def place_panels(
    canvas: tuple[int, int],
    body_size: tuple[int, int],
    name_size: tuple[int, int],
    *,
    margin: int,
    inset: int,
    body_x: int = -1,
    body_y: int = -1,
    name_x: int = -1,
    name_y: int = -1,
    body_padding: int,
    name_padding: int,
    body_outline: int,
    name_outline: int,
    top_extra: int,
) -> Layout:
    cw, ch = canvas
    bw, bh = body_size
    nw, nh = name_size
    bx = (cw - bw) // 2 if body_x == -1 else body_x
    by = ch - margin - bh if body_y == -1 else body_y
    nx = bx + inset if name_x == -1 else name_x
    ny = by - nh // 2 if name_y == -1 else name_y
    body = Rect(bx, by, bw, bh)
    name = Rect(nx, ny, nw, nh)
    for rect in (body, name):
        if rect.x < 0 or rect.y < 0 or rect.x + rect.width > cw or rect.y + rect.height > ch:
            raise LayoutError("error.outside")
    return Layout(
        body,
        name,
        (bx + body_padding + body_outline, by + body_padding + body_outline + top_extra),
        (nx + name_padding + name_outline, ny + name_padding + name_outline),
    )


def validate_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise LayoutError("error.empty")
    # Bound Pango work and accidental pasted documents; this is not a visual fit limit.
    if len(text) > 10000:
        raise LayoutError("error.long")
    if any(ord(char) < 32 and char not in "\n\t" for char in text):
        raise LayoutError("error.control")
    return text


def require_finite(value: float) -> None:
    if not math.isfinite(value):
        raise LayoutError("error.number")


def _clusters(text: str) -> list[str]:
    """Keep combining marks, emoji modifiers and ZWJ sequences on one line."""
    clusters: list[str] = []
    for char in text:
        join = (
            unicodedata.category(char).startswith("M")
            or char == "\u200d"
            or (clusters and clusters[-1].endswith("\u200d"))
            or 0x1F3FB <= ord(char) <= 0x1F3FF
            or (
                clusters
                and 0x1F1E6 <= ord(char) <= 0x1F1FF
                and len(clusters[-1]) == 1
                and 0x1F1E6 <= ord(clusters[-1]) <= 0x1F1FF
            )
        )
        if clusters and join:
            clusters[-1] += char
        else:
            clusters.append(char)
    return clusters


def wrap_text(text: str, width: int, measure: Callable[[str], int]) -> str:
    """Wrap using GIMP font metrics. Preserve explicit paragraphs and Japanese punctuation."""
    if width < 1:
        raise LayoutError("error.width")
    lines: list[str] = []
    closing = "、。，．！？：；）］｝〉》」』】〕…"
    opening = "（［｛〈《「『【〔"
    for paragraph in text.split("\n"):
        remaining = _clusters(paragraph)
        if not remaining:
            lines.append("")
        while remaining:
            low, high = 0, len(remaining)
            while low < high:
                middle = (low + high + 1) // 2
                if measure("".join(remaining[:middle])) <= width:
                    low = middle
                else:
                    high = middle - 1
            if low == 0:
                raise LayoutError("error.width")
            end = low
            if end < len(remaining):
                # Prefer a word boundary for spaced languages; CJK falls back to glyph boundaries.
                spaces = [i + 1 for i, char in enumerate(remaining[:end]) if char.isspace()]
                if spaces:
                    end = spaces[-1]
                while end > 1 and (
                    remaining[end][0] in closing or remaining[end - 1][-1] in opening
                ):
                    end -= 1
            lines.append("".join(remaining[:end]))
            remaining = remaining[end:]
    return "\n".join(lines)
