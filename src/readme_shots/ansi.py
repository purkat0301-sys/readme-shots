"""Turn text with ANSI escape codes into styled spans. Standard library only."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

_CSI = re.compile(r"\x1b\[([0-9;:]*)([A-Za-z])")
_OSC = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
_OTHER_ESC = re.compile(r"\x1b[()][A-Za-z0-9]|\x1b[=>78MDEHc]")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

# xterm palette for the 16 standard colours; the theme maps these names to hex
NAMES = ["black", "red", "green", "yellow", "blue", "magenta", "cyan", "white"]


@dataclass(frozen=True)
class Style:
    fg: str | None = None  # "red", "bright-red", "#rrggbb" or None
    bold: bool = False
    dim: bool = False
    italic: bool = False
    underline: bool = False


@dataclass(frozen=True)
class Span:
    text: str
    style: Style


def char_width(ch: str) -> int:
    """Terminal cell width: 2 for wide East Asian characters, 0 for combining marks."""
    if unicodedata.combining(ch):
        return 0
    return 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1


def text_width(text: str) -> int:
    return sum(char_width(c) for c in text)


def _xterm_256(n: int) -> str | None:
    if n < 8:
        return NAMES[n]
    if n < 16:
        return "bright-" + NAMES[n - 8]
    if n < 232:
        n -= 16
        levels = [0, 95, 135, 175, 215, 255]
        return "#%02x%02x%02x" % (levels[n // 36], levels[(n // 6) % 6], levels[n % 6])
    g = 8 + (n - 232) * 10
    return "#%02x%02x%02x" % (g, g, g)


def _apply_sgr(style: Style, params: str) -> Style:
    codes = [int(p) if p.isdigit() else 0 for p in re.split(r"[;:]", params)] if params else [0]
    i = 0
    fg, bold, dim, italic, underline = style.fg, style.bold, style.dim, style.italic, style.underline
    while i < len(codes):
        c = codes[i]
        if c == 0:
            fg, bold, dim, italic, underline = None, False, False, False, False
        elif c == 1:
            bold = True
        elif c == 2:
            dim = True
        elif c == 3:
            italic = True
        elif c == 4:
            underline = True
        elif c == 22:
            bold = dim = False
        elif c == 23:
            italic = False
        elif c == 24:
            underline = False
        elif 30 <= c <= 37:
            fg = NAMES[c - 30]
        elif c == 39:
            fg = None
        elif 90 <= c <= 97:
            fg = "bright-" + NAMES[c - 90]
        elif c in (38, 48):
            if i + 1 < len(codes) and codes[i + 1] == 5 and i + 2 < len(codes):
                if c == 38:
                    fg = _xterm_256(min(codes[i + 2], 255))
                i += 2
            elif i + 1 < len(codes) and codes[i + 1] == 2 and i + 4 < len(codes):
                if c == 38:
                    fg = "#%02x%02x%02x" % tuple(min(v, 255) for v in codes[i + 2:i + 5])
                i += 4
        i += 1
    return Style(fg, bold, dim, italic, underline)


def _expand_tabs(line: str) -> str:
    out, col = [], 0
    for ch in line:
        if ch == "\t":
            pad = 8 - col % 8
            out.append(" " * pad)
            col += pad
        else:
            out.append(ch)
            col += char_width(ch)
    return "".join(out)


def parse(text: str) -> list[list[Span]]:
    """Split `text` into lines of styled spans.

    Carriage returns keep only the text after the last one (progress bars),
    cursor and OSC sequences are dropped, and styles carry over between lines.
    """
    text = text.replace("\r\n", "\n")
    text = _OSC.sub("", text)
    style = Style()
    lines: list[list[Span]] = []
    for raw in text.split("\n"):
        if "\r" in raw:
            raw = raw.split("\r")[-1]
        raw = _OTHER_ESC.sub("", raw)
        spans: list[Span] = []
        pos, buf = 0, []
        line_style = style
        for m in _CSI.finditer(raw):
            seg = raw[pos:m.start()]
            if seg:
                buf.append(seg)
            if m.group(2) == "m":
                if buf:
                    spans.append(Span("".join(buf), line_style))
                    buf = []
                style = _apply_sgr(style, m.group(1))
                line_style = style
            pos = m.end()
        tail = raw[pos:]
        if tail:
            buf.append(tail)
        if buf:
            spans.append(Span("".join(buf), line_style))
        spans = [Span(_CONTROL.sub("", _expand_tabs(s.text)), s.style) for s in spans]
        lines.append([s for s in spans if s.text])
    while lines and not lines[-1]:
        lines.pop()
    return lines


def strip(text: str) -> str:
    """The plain text of `text` as a terminal would show it."""
    return "\n".join("".join(s.text for s in line) for line in parse(text))


def wrap(lines: list[list[Span]], cols: int) -> list[list[Span]]:
    """Hard-wrap styled lines at `cols` terminal cells."""
    out: list[list[Span]] = []
    for line in lines:
        cur: list[Span] = []
        width = 0
        for span in line:
            buf = ""
            for ch in span.text:
                w = char_width(ch)
                if width + w > cols and (cur or buf):
                    if buf:
                        cur.append(Span(buf, span.style))
                    out.append(cur)
                    cur, buf, width = [], "", 0
                buf += ch
                width += w
            if buf:
                cur.append(Span(buf, span.style))
        out.append(cur)
    return out
