"""Run commands, normalise their output and render or check shots."""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

from .ansi import strip
from .svg import digest, render, stored_digest
from .textdiff import svg_diff


class ShotError(Exception):
    pass


@dataclass
class Shot:
    output: str
    command: list[str] | str
    show: str = ""
    cwd: str = "."
    title: str = ""
    cols: int = 100
    max_lines: int = 40
    theme: str = "dark"
    color: bool = True
    shell: bool = False
    expect_exit: int = 0
    timeout: float = 120.0
    env: dict[str, str] = field(default_factory=dict)
    normalize: list[dict[str, str]] = field(default_factory=list)

    def shown(self) -> str:
        if self.show:
            return self.show
        return self.command if isinstance(self.command, str) else shlex.join(self.command)


KNOWN = set(Shot.__dataclass_fields__)


def load_config(path: Path) -> list[Shot]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ShotError(f"cannot read {path}: {exc}") from exc
    items = data.get("shots") if isinstance(data, dict) else None
    if not isinstance(items, list) or not items:
        raise ShotError(f'{path}: expected {{"shots": [ ... ]}} with at least one shot')
    shots = []
    for n, item in enumerate(items, 1):
        unknown = set(item) - KNOWN
        if unknown:
            raise ShotError(f"{path}: shot {n}: unknown keys {sorted(unknown)}")
        if "output" not in item or "command" not in item:
            raise ShotError(f"{path}: shot {n}: 'output' and 'command' are required")
        if item.get("theme", "dark") not in ("dark", "light"):
            raise ShotError(f"{path}: shot {n}: theme must be dark or light")
        shots.append(Shot(**item))
    return shots


def capture(shot: Shot, base: Path) -> tuple[str, int]:
    """Run the command; return (combined output, exit code)."""
    env = dict(os.environ)
    env.update({"TERM": "xterm-256color", "COLUMNS": str(shot.cols), "PYTHONUNBUFFERED": "1"})
    if shot.color:
        env.pop("NO_COLOR", None)
        env.update({"FORCE_COLOR": "1", "CLICOLOR_FORCE": "1"})
    else:
        for k in ("FORCE_COLOR", "CLICOLOR_FORCE"):
            env.pop(k, None)
        env["NO_COLOR"] = "1"
    env["PATH"] = os.path.dirname(sys.executable) + os.pathsep + env.get("PATH", "")  # find sibling console scripts
    env.update(shot.env)
    cmd = shot.command if shot.shell else (shlex.split(shot.command) if isinstance(shot.command, str) else shot.command)
    if shot.shell and not isinstance(cmd, str):
        cmd = shlex.join(cmd)
    if not shot.shell and cmd and cmd[0] in ("python", "python3"):
        cmd = [sys.executable, *cmd[1:]]  # portable configs: "python" means the interpreter running readme-shots
    cwd = (base / shot.cwd).resolve()
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, shell=shot.shell, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=shot.timeout)
    except FileNotFoundError as exc:
        raise ShotError(f"command not found: {exc.filename}") from exc
    except subprocess.TimeoutExpired as exc:
        raise ShotError(f"timed out after {shot.timeout}s: {shot.shown()}") from exc
    return proc.stdout + proc.stderr, proc.returncode


def normalise(text: str, rules: list[dict[str, str]], base: Path) -> str:
    # absolute paths of the working tree never belong in a README image
    text = text.replace(str(base.resolve()), ".")
    for rule in rules:
        text = re.sub(rule["pattern"], rule.get("replace", ""), text)
    return text


def build_svg(shot: Shot, base: Path, text: str | None = None) -> tuple[str, str]:
    """Return (svg, plain text). Runs the command unless `text` is given."""
    if text is None:
        text, code = capture(shot, base)
        if code != shot.expect_exit:
            raise ShotError(
                f"{shot.shown()}: exit code {code}, expected {shot.expect_exit} "
                f"(set expect_exit if a failing command is the point of the shot)\n{strip(text)[-600:]}"
            )
    text = normalise(text, shot.normalize, base)
    svg = render(text, shot.shown(), shot.title, shot.cols, shot.max_lines, shot.theme)
    return svg, strip(text)


def write_shot(shot: Shot, base: Path) -> Path:
    svg, _ = build_svg(shot, base)
    out = base / shot.output
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(svg, encoding="utf-8")
    return out


def check_shot(shot: Shot, base: Path, diff: bool = False) -> tuple[str, str]:
    """Return (status, detail): ok | missing | stale-output | stale-renderer.

    With diff=True a stale-output detail ends with a unified diff of the visible text.
    """
    out = base / shot.output
    if not out.exists():
        return "missing", f"{shot.output} does not exist"
    svg, _ = build_svg(shot, base)
    current = out.read_text(encoding="utf-8")
    if current == svg:
        return "ok", ""
    if stored_digest(current) != stored_digest(svg):
        detail = f"{shot.output}: the command prints something different now"
        if diff:
            text = svg_diff(current, svg, shot.output)
            detail += "\n" + (text or "(no visible text change; only colour or style differs)")
        return "stale-output", detail
    return "stale-renderer", f"{shot.output}: same output, but rendered by a different readme-shots version"
