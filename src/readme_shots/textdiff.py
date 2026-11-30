"""Read the visible text back out of a readme-shots SVG and diff two of them.

Both sides of the diff are read from SVGs drawn by the same renderer, so wrapping,
truncation and the working-directory replacement are identical on both sides and
only real output changes show up.
"""

from __future__ import annotations

import difflib
import xml.etree.ElementTree as ET

from .svg import BAR_H, LINE_H, PAD

SVG_NS = "{http://www.w3.org/2000/svg}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def svg_lines(svg: str) -> list[str]:
    """Return the terminal lines (prompt first) drawn in a readme-shots SVG."""
    try:
        root = ET.fromstring(svg)
    except ET.ParseError:
        return []
    first_y = BAR_H + PAD + 14
    rows: dict[int, str] = {}
    for el in root.iter(f"{SVG_NS}text"):
        if el.get(XML_SPACE) != "preserve":
            continue  # the window title is not terminal text
        try:
            y = float(el.get("y", ""))
        except ValueError:
            continue
        rows[round((y - first_y) / LINE_H)] = "".join(el.itertext())
    if not rows:
        return []
    return [rows.get(i, "") for i in range(max(rows) + 1)]


def svg_diff(old_svg: str, new_svg: str, name: str = "screenshot") -> str:
    """Unified diff of the text in two SVGs; empty string when the text is the same."""
    diff = difflib.unified_diff(svg_lines(old_svg), svg_lines(new_svg),
                                f"{name} (in the repo)", f"{name} (command now)", lineterm="")
    return "\n".join(diff)
