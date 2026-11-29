"""Render styled lines as a terminal-window SVG. No fonts or scripts are embedded."""

from __future__ import annotations

import hashlib
from xml.sax.saxutils import escape, quoteattr

from . import __version__
from .ansi import Span, parse, text_width, wrap

THEMES = {
    "dark": {
        "bg": "#1e1e2e", "bar": "#2b2b3c", "fg": "#d8dee9", "title": "#9aa0b5", "prompt": "#7ee787", "border": "#3a3a4d",
        "colors": {
            "black": "#45475a", "red": "#f38ba8", "green": "#a6e3a1", "yellow": "#f9e2af",
            "blue": "#89b4fa", "magenta": "#f5c2e7", "cyan": "#94e2d5", "white": "#bac2de",
            "bright-black": "#6c7086", "bright-red": "#ff9fb8", "bright-green": "#b8f0b4", "bright-yellow": "#fff0c0",
            "bright-blue": "#a6c8ff", "bright-magenta": "#ffd0f0", "bright-cyan": "#a8f0e4", "bright-white": "#ffffff",
        },
    },
    "light": {
        "bg": "#ffffff", "bar": "#eceef2", "fg": "#24292f", "title": "#57606a", "prompt": "#1a7f37", "border": "#d0d7de",
        "colors": {
            "black": "#24292f", "red": "#cf222e", "green": "#1a7f37", "yellow": "#9a6700",
            "blue": "#0969da", "magenta": "#8250df", "cyan": "#1b7c83", "white": "#6e7781",
            "bright-black": "#57606a", "bright-red": "#a40e26", "bright-green": "#116329", "bright-yellow": "#7d4e00",
            "bright-blue": "#0550ae", "bright-magenta": "#6639ba", "bright-cyan": "#17636a", "bright-white": "#24292f",
        },
    },
}

FONT = "ui-monospace, SFMono-Regular, Menlo, Consolas, 'DejaVu Sans Mono', 'Liberation Mono', monospace"
FONT_SIZE = 14
CHAR_W = 8.4  # advance of a monospace glyph at 14px (0.6 em); textLength pins every line to it
LINE_H = 20
PAD = 18
BAR_H = 38


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _fill(color: str | None, theme: dict) -> str:
    if color is None:
        return theme["fg"]
    return color if color.startswith("#") else theme["colors"][color]


def _tspan(span: Span, theme: dict) -> str:
    s = span.style
    attrs = [f'fill="{_fill(s.fg, theme)}"']
    if s.bold:
        attrs.append('font-weight="bold"')
    if s.italic:
        attrs.append('font-style="italic"')
    if s.dim:
        attrs.append('opacity="0.65"')
    if s.underline:
        attrs.append('text-decoration="underline"')
    return f"<tspan {' '.join(attrs)}>{escape(span.text)}</tspan>"


def render(output: str, shown: str, title: str = "", cols: int = 100, max_lines: int = 40,
           theme: str = "dark", truncate_note: bool = True) -> str:
    """Return an SVG screenshot. `output` is the raw text the command printed (ANSI allowed)."""
    t = THEMES[theme]
    lines = wrap(parse(output), cols)
    omitted = 0
    if len(lines) > max_lines:
        omitted = len(lines) - max_lines
        lines = lines[:max_lines]
    prompt_cols = text_width(shown) + 2
    content_cols = max([prompt_cols] + [sum(text_width(s.text) for s in ln) for ln in lines] + [40])
    if omitted and truncate_note:
        note = f"... {omitted} more line{'s' if omitted != 1 else ''} not shown"
        content_cols = max(content_cols, len(note))
    width = round(PAD * 2 + content_cols * CHAR_W)
    rows = 1 + len(lines) + (1 if omitted and truncate_note else 0)
    height = BAR_H + PAD + rows * LINE_H + PAD
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label={quoteattr("Terminal screenshot: " + shown)}>',
        f'<metadata>readme-shots {__version__}; output-sha256={digest(output)}; command={escape(shown)}</metadata>',
        f'<rect width="{width}" height="{height}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>',
        f'<path d="M0 {BAR_H} V10 a10 10 0 0 1 10 -10 H{width - 10} a10 10 0 0 1 10 10 V{BAR_H} Z" fill="{t["bar"]}"/>',
    ]
    for i, c in enumerate(("#ff5f56", "#ffbd2e", "#27c93f")):
        out.append(f'<circle cx="{20 + i * 20}" cy="{BAR_H // 2}" r="6" fill="{c}"/>')
    if title:
        out.append(f'<text x="{width / 2}" y="{BAR_H // 2 + 5}" text-anchor="middle" font-family="{FONT}" '
                   f'font-size="13" fill="{t["title"]}">{escape(title)}</text>')
    y = BAR_H + PAD + 14
    common = f'font-family="{FONT}" font-size="{FONT_SIZE}" xml:space="preserve" style="white-space:pre"'
    out.append(f'<text x="{PAD}" y="{y}" {common} textLength="{round(prompt_cols * CHAR_W, 1)}" lengthAdjust="spacing">'
               f'<tspan fill="{t["prompt"]}" font-weight="bold">$ </tspan>'
               f'<tspan fill="{t["fg"]}" font-weight="bold">{escape(shown)}</tspan></text>')
    for line in lines:
        y += LINE_H
        n = sum(text_width(s.text) for s in line)
        if n == 0:
            continue
        spans = "".join(_tspan(s, t) for s in line)
        out.append(f'<text x="{PAD}" y="{y}" {common} fill="{t["fg"]}" textLength="{round(n * CHAR_W, 1)}" '
                   f'lengthAdjust="spacing">{spans}</text>')
    if omitted and truncate_note:
        y += LINE_H
        out.append(f'<text x="{PAD}" y="{y}" {common} fill="{t["title"]}">... {omitted} more '
                   f'line{"s" if omitted != 1 else ""} not shown</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def stored_digest(svg: str) -> str | None:
    marker = "output-sha256="
    i = svg.find(marker)
    return svg[i + len(marker): i + len(marker) + 16] if i >= 0 else None
