"""Replace only owned outlines, retaining editable text and unrelated layers."""

import json
import math
import re
from dataclasses import dataclass

from gi.repository import Gegl, Gimp
from outline_i18n import tr

MARKER = "serif-text-outline-v1"


class OutlineError(ValueError):
    pass


@dataclass(frozen=True)
class Settings:
    inner_width: int
    outer_width: int
    inner_color: Gegl.Color
    outer_color: Gegl.Color

    def serialize(self) -> dict:
        return {
            "inner-width": self.inner_width,
            "outer-width": self.outer_width,
            "inner-color": list(self.inner_color.get_rgba()),
            "outer-color": list(self.outer_color.get_rgba()),
        }

    @staticmethod
    def from_config(config: Gimp.ProcedureConfig) -> "Settings":
        colors = []
        for key in ("inner-color", "outer-color"):
            value = config.get_property(key)
            if not isinstance(value, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise OutlineError(tr("error.color"))
            colors.append(Gegl.Color.new(value))
        return Settings(
            config.get_property("inner-width"), config.get_property("outer-width"), *colors
        )

    @staticmethod
    def deserialize(data: dict) -> "Settings":
        widths = [data[key] for key in ("inner-width", "outer-width")]
        if any(type(value) is not int or not 0 <= value <= 100 for value in widths):
            raise ValueError("width")
        colors = []
        for key in ("inner-color", "outer-color"):
            rgba = data[key]
            if (
                not isinstance(rgba, list)
                or len(rgba) != 4
                or any(
                    type(value) not in (int, float)
                    or not math.isfinite(value)
                    or not 0 <= value <= 1
                    for value in rgba
                )
            ):
                raise ValueError("color")
            color = Gegl.Color.new("black")
            color.set_rgba(*rgba)
            colors.append(color)
        return Settings(*widths, *colors)


def _owned_groups(
    image: Gimp.Image, text: Gimp.TextLayer
) -> list[tuple[Gimp.GroupLayer, Settings]]:
    matches = []

    def visit(layers):
        for layer in layers:
            if not isinstance(layer, Gimp.GroupLayer):
                continue
            parasite = layer.get_parasite(MARKER)
            if parasite is not None:
                try:
                    data = json.loads(bytes(parasite.get_data()).decode("utf-8"))
                    if not isinstance(data, dict):
                        raise ValueError("metadata object")
                    if data.get("text-tattoo") == text.get_tattoo():
                        if data.get("schema") != 1:
                            raise ValueError("metadata version")
                        matches.append((layer, Settings.deserialize(data["settings"])))
                except (ValueError, KeyError, TypeError, UnicodeError) as error:
                    raise OutlineError(tr("error.metadata")) from error
            else:
                visit(layer.get_children())

    visit(image.get_layers())
    return matches


def _build(image: Gimp.Image, text: Gimp.TextLayer, settings: Settings) -> Gimp.GroupLayer | None:
    radius = settings.inner_width + settings.outer_width
    if radius == 0:
        return None
    _, x, y = text.get_offsets()
    width, height = text.get_width() + 2 * radius, text.get_height() + 2 * radius
    parent = text.get_parent()
    group = Gimp.GroupLayer.new(image, tr("group", text=text.get_name()))
    image.insert_layer(group, parent, image.get_item_position(text) + 1)
    # Attach ownership immediately so a partially built group can always be identified.
    metadata = json.dumps(
        {"schema": 1, "text-tattoo": text.get_tattoo(), "settings": settings.serialize()}
    )
    group.attach_parasite(Gimp.Parasite.new(MARKER, 1, list(metadata.encode("utf-8"))))
    try:
        layer_type = (
            Gimp.ImageType.RGBA_IMAGE
            if image.get_base_type() == Gimp.ImageBaseType.RGB
            else Gimp.ImageType.GRAYA_IMAGE
        )
        for key, grow, color in (
            ("outer", radius if settings.outer_width else 0, settings.outer_color),
            ("inner", settings.inner_width, settings.inner_color),
        ):
            if grow == 0:
                continue
            layer = Gimp.Layer.new(
                image, tr(key), width, height, layer_type, 100, Gimp.LayerMode.NORMAL
            )
            image.insert_layer(layer, group, 0)
            layer.fill(Gimp.FillType.TRANSPARENT)
            layer.set_offsets(x - radius, y - radius)
            image.select_item(Gimp.ChannelOps.REPLACE, text)
            Gimp.Selection.grow(image, grow)
            Gimp.context_set_foreground(color)
            layer.edit_fill(Gimp.FillType.FOREGROUND)
        return group
    except Exception:
        image.remove_layer(group)
        raise


def update_outlines(
    image: Gimp.Image, texts: list[Gimp.TextLayer], config: Gimp.ProcedureConfig
) -> None:
    if not texts or any(
        not isinstance(text, Gimp.TextLayer) or text.get_image() != image for text in texts
    ):
        raise OutlineError(tr("error.text"))
    plan = []
    for text in texts:
        previous = _owned_groups(image, text)
        settings = (
            previous[0][1]
            if previous and config.get_property("reuse-settings")
            else Settings.from_config(config)
        )
        plan.append((text, previous, settings))
    selected_layers, selected_channels = image.get_selected_layers(), image.get_selected_channels()
    saved_selection = None
    created = []
    Gimp.context_push()
    image.undo_group_start()
    try:
        Gimp.context_set_defaults()
        if not Gimp.Selection.is_empty(image):
            saved_selection = Gimp.Selection.save(image)
        for text, _previous, settings in plan:
            group = _build(image, text, settings)
            if group is not None:
                created.append(group)
        for _text, previous, _settings in plan:
            for old, _style in previous:
                image.remove_layer(old)
    except Exception:
        for group in created:
            image.remove_layer(group)
        raise
    finally:
        try:
            if saved_selection is not None:
                image.select_item(Gimp.ChannelOps.REPLACE, saved_selection)
                image.remove_channel(saved_selection)
            else:
                Gimp.Selection.none(image)
            image.set_selected_layers(selected_layers)
            if selected_channels:
                image.set_selected_channels(selected_channels)
        finally:
            image.undo_group_end()
            Gimp.context_pop()
