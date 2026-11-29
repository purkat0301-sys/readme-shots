from readme_shots.ansi import Span, Style, char_width, parse, strip, text_width, wrap


def test_plain_text_roundtrip():
    assert strip("a\nb  c\n") == "a\nb  c"


def test_basic_colors_and_reset():
    (line,) = parse("\x1b[31mred\x1b[0m plain")
    assert line == [Span("red", Style(fg="red")), Span(" plain", Style())]


def test_bold_bright_and_combined_codes():
    (line,) = parse("\x1b[1;92mgo\x1b[22;39m!")
    assert line[0].style == Style(fg="bright-green", bold=True)
    assert line[1].style == Style(fg=None, bold=False)


def test_256_and_truecolor():
    (line,) = parse("\x1b[38;5;196mA\x1b[38;2;1;2;3mB\x1b[38;5;244mC")
    assert [s.style.fg for s in line] == ["#ff0000", "#010203", "#808080"]


def test_style_carries_across_lines():
    lines = parse("\x1b[33mone\ntwo\x1b[0m")
    assert lines[1][0].style.fg == "yellow"


def test_carriage_return_keeps_last_frame():
    assert strip("10%\r50%\r100% done\nnext") == "100% done\nnext"


def test_cursor_and_osc_sequences_are_dropped():
    assert strip("\x1b[2K\x1b[1Ahello\x1b]0;title\x07 world") == "hello world"


def test_tabs_expand_to_eight_columns():
    assert strip("a\tb") == "a" + " " * 7 + "b"


def test_control_characters_removed():
    assert strip("a\x00b\x08c") == "abc"


def test_trailing_blank_lines_trimmed():
    assert len(parse("x\n\n\n")) == 1


def test_wide_characters_count_double():
    assert char_width("\u4e2d") == 2 and char_width("a") == 1 and char_width("\u0301") == 0
    assert text_width("a\u4e2db") == 4


def test_wrap_splits_at_columns_and_keeps_style():
    lines = wrap(parse("\x1b[31mabcdefgh\x1b[0m"), 3)
    assert ["".join(s.text for s in ln) for ln in lines] == ["abc", "def", "gh"]
    assert all(s.style.fg == "red" for ln in lines for s in ln)


def test_wrap_leaves_short_lines_alone():
    assert len(wrap(parse("ab\ncd"), 10)) == 2
