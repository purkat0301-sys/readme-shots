import xml.etree.ElementTree as ET

import pytest

from readme_shots.svg import THEMES, digest, render, stored_digest


def parsed(svg):
    return ET.fromstring(svg)


def test_svg_is_well_formed_xml_with_dimensions():
    root = parsed(render("hello\nworld", "echo hi", "t"))
    assert root.tag.endswith("svg")
    assert int(root.get("width")) > 100 and int(root.get("height")) > 80


def test_special_characters_are_escaped():
    svg = render("<b>&\"'</b>", "echo '<x>' && y")
    root = parsed(svg)
    assert "<b>&" not in svg
    text = "".join(root.itertext())
    assert "<b>&\"'</b>" in text and "echo '<x>' && y" in text


def test_height_grows_with_lines():
    short = parsed(render("a", "x"))
    long = parsed(render("a\nb\nc\nd", "x"))
    assert int(long.get("height")) - int(short.get("height")) == 60


def test_truncation_adds_note():
    svg = render("\n".join(str(i) for i in range(10)), "x", max_lines=3)
    assert "7 more lines not shown" in svg
    assert "\n9<" not in svg and ">9<" not in svg


def test_wrapping_limits_width():
    wide = parsed(render("x" * 300, "x", cols=50))
    assert int(wide.get("width")) < 50 * 8.4 + 60


def test_rendering_is_deterministic():
    assert render("a\x1b[31mb\x1b[0m", "cmd", "t") == render("a\x1b[31mb\x1b[0m", "cmd", "t")


def test_both_themes_render_all_ansi_names():
    from readme_shots.ansi import NAMES
    for name in THEMES:
        colors = THEMES[name]["colors"]
        for n in NAMES:
            assert n in colors and "bright-" + n in colors
        parsed(render("\x1b[91mx", "c", theme=name))


def test_digest_is_stored_in_metadata_and_tracks_output():
    a, b = render("one", "c"), render("two", "c")
    assert stored_digest(a) == digest("one") != stored_digest(b)


def test_empty_output_renders_prompt_only():
    root = parsed(render("", "true"))
    assert "true" in "".join(root.itertext())


def test_underline_italic_dim_attributes():
    svg = render("\x1b[2mdim\x1b[0m \x1b[3mit\x1b[0m \x1b[4mu\x1b[0m", "c")
    assert 'opacity="0.65"' in svg and 'font-style="italic"' in svg and 'text-decoration="underline"' in svg


def test_unknown_theme_raises():
    with pytest.raises(KeyError):
        render("x", "c", theme="nope")


def test_svg_lines_round_trip_keeps_blank_lines_and_skips_title():
    from readme_shots.textdiff import svg_diff, svg_lines

    svg = render("first\n\n<b> & third\n", "tool --flag", title="my title")
    assert svg_lines(svg) == ["$ tool --flag", "first", "", "<b> & third"]
    assert svg_diff(svg, svg) == ""
    assert svg_lines("not xml") == []
