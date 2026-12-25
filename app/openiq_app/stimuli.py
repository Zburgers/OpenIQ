"""Validate the pinned SVG layout and strip identifying metadata."""

from xml.etree import ElementTree as ET

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
CELLS = {(x, y) for x in (0, 110, 220) for y in (0, 110, 220)}
ANSWER_CELL = (220, 220)
SHAPES = {"rect", "circle", "polygon"}
GEOMETRY = {
    "rect": {"x", "y", "width", "height"},
    "circle": {"cx", "cy", "r"},
    "polygon": {"points"},
}
PAINT = {"stroke", "stroke-width", "fill"}


class StimulusError(ValueError):
    pass


def tag(element):
    return element.tag.removeprefix(f"{{{SVG_NS}}}")


def clean(element, allowed):
    # The verified source contains no references. Reject them instead of
    # stripping their targets and accidentally altering the illustration.
    for key, value in list(element.attrib.items()):
        if key.endswith("href") or "url(" in value.lower():
            raise StimulusError("Unexpected SVG reference")
        if key not in allowed:
            del element.attrib[key]
    element.text = element.tail = None


def box(element):
    try:
        x, y, width, height = (int(element.attrib[key]) for key in ("x", "y", "width", "height"))
    except (KeyError, ValueError):
        raise StimulusError("Invalid matrix cell geometry") from None
    if (width, height) != (100, 100) or (x, y) not in CELLS:
        raise StimulusError("Invalid matrix cell geometry")
    return x, y


def matrix_svg(data: bytes) -> tuple[str, bool]:
    root = ET.fromstring(data)
    if tag(root) != "svg" or root.get("viewBox") != "0 0 320 320":
        raise StimulusError("Unexpected matrix canvas")
    clean(root, {"viewBox"})
    frames, figures = set(), set()
    blanked = False
    for child in list(root):
        position = box(child)
        if tag(child) == "rect":
            if position in frames or len(child) or any(
                child.get(key) != value
                for key, value in {"fill": "#ffffff", "stroke": "#000000", "stroke-width": "1"}.items()
            ):
                raise StimulusError("Unexpected matrix frame")
            frames.add(position)
            clean(child, GEOMETRY["rect"] | PAINT)
        elif tag(child) == "svg":
            if position in figures:
                raise StimulusError("Duplicate matrix figure")
            figures.add(position)
            if position == ANSWER_CELL:
                blanked = any(tag(shape) != "defs" or len(shape) for shape in child)
                root.remove(child)
                continue
            clean(child, GEOMETRY["rect"])
            child.set("overflow", "hidden")
            for shape in list(child):
                if tag(shape) == "defs" and not len(shape):
                    child.remove(shape)
                    continue
                if tag(shape) not in SHAPES or len(shape):
                    raise StimulusError("Unexpected matrix drawing")
                clean(shape, GEOMETRY[tag(shape)] | PAINT)
        else:
            raise StimulusError("Unexpected matrix element")
    if frames != CELLS or figures - {ANSWER_CELL} != CELLS - {ANSWER_CELL}:
        raise StimulusError("Incomplete matrix layout")
    return ET.tostring(root, encoding="unicode"), blanked


def palette_svg(data: bytes) -> str:
    root = ET.fromstring(data)
    if tag(root) != "svg" or root.get("viewBox") != "0 0 100 100":
        raise StimulusError("Unexpected palette canvas")
    clean(root, {"viewBox"})
    for child in list(root):
        if tag(child) == "defs" and not len(child):
            root.remove(child)
        elif tag(child) in SHAPES and not len(child):
            clean(child, GEOMETRY[tag(child)] | PAINT)
        else:
            raise StimulusError("Unexpected palette drawing")
    return ET.tostring(root, encoding="unicode")
