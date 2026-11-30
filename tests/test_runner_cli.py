import json
import sys
from pathlib import Path

import pytest

from readme_shots.cli import main
from readme_shots.runner import Shot, ShotError, capture, load_config, normalise

PY = sys.executable


def write_cfg(tmp, shots):
    cfg = tmp / "readme-shots.json"
    cfg.write_text(json.dumps({"shots": shots}), encoding="utf-8")
    return cfg


def shot(out="out.svg", code="print('hello')", **kw):
    return {"output": out, "command": ["python", "-c", code], "show": "python demo.py", **kw}


def test_capture_runs_command_and_merges_streams(tmp_path):
    s = Shot(output="x", command=["python", "-c", "import sys;print('o');print('e',file=sys.stderr)"])
    text, code = capture(s, tmp_path)
    assert code == 0 and "o" in text and "e" in text


def test_capture_forces_color_unless_disabled(tmp_path):
    probe = "import os;print(os.environ.get('FORCE_COLOR'), os.environ.get('NO_COLOR'))"
    assert capture(Shot("x", ["python", "-c", probe]), tmp_path)[0].split() == ["1", "None"]
    assert capture(Shot("x", ["python", "-c", probe], color=False), tmp_path)[0].split() == ["None", "1"]


def test_capture_uses_cwd_and_env(tmp_path):
    (tmp_path / "sub").mkdir()
    s = Shot("x", ["python", "-c", "import os;print(os.getcwd().split(os.sep)[-1], os.environ['K'])"], cwd="sub", env={"K": "v"})
    assert capture(s, tmp_path)[0].split() == ["sub", "v"]


def test_capture_missing_command_and_timeout(tmp_path):
    with pytest.raises(ShotError, match="not found"):
        capture(Shot("x", ["definitely-not-a-command-xyz"]), tmp_path)
    with pytest.raises(ShotError, match="timed out"):
        capture(Shot("x", ["python", "-c", "import time;time.sleep(5)"], timeout=0.3), tmp_path)


def test_normalise_replaces_workdir_and_rules(tmp_path):
    text = f"at {tmp_path}/a.py took 12.3s"
    out = normalise(text, [{"pattern": r"\d+\.\ds", "replace": "<t>"}], tmp_path)
    assert out == "at ./a.py took <t>"


def test_load_config_validates(tmp_path):
    with pytest.raises(ShotError, match="unknown keys"):
        load_config(write_cfg(tmp_path, [{"output": "a", "command": "x", "bogus": 1}]))
    with pytest.raises(ShotError, match="required"):
        load_config(write_cfg(tmp_path, [{"output": "a"}]))
    with pytest.raises(ShotError, match="theme"):
        load_config(write_cfg(tmp_path, [{"output": "a", "command": "x", "theme": "neon"}]))
    with pytest.raises(ShotError, match="at least one"):
        load_config(write_cfg(tmp_path, []))
    (tmp_path / "bad.json").write_text("{nope")
    with pytest.raises(ShotError, match="cannot read"):
        load_config(tmp_path / "bad.json")


def test_build_then_check_ok(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot()])
    assert main(["check", str(cfg)]) == 1  # nothing built yet
    assert "MISSING" in capsys.readouterr().out
    assert main(["build", str(cfg)]) == 0
    assert (tmp_path / "out.svg").exists()
    assert main(["check", str(cfg)]) == 0
    assert "ok" in capsys.readouterr().out


def test_check_detects_changed_output(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot()])
    main(["build", str(cfg)])
    write_cfg(tmp_path, [shot(code="print('changed')")])
    assert main(["check", str(cfg)]) == 1
    out = capsys.readouterr().out
    assert "STALE-OUTPUT" in out and "Run: readme-shots build" in out


def test_check_detects_hand_edited_svg_as_stale_renderer(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot()])
    main(["build", str(cfg)])
    svg = tmp_path / "out.svg"
    svg.write_text(svg.read_text().replace("<rect", "<rect data-edited='1'", 1))
    assert main(["check", str(cfg)]) == 1
    assert "STALE-RENDERER" in capsys.readouterr().out


def test_expect_exit_is_enforced(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot(code="import sys;print('boom');sys.exit(3)")])
    assert main(["build", str(cfg)]) == 2
    assert "exit code 3, expected 0" in capsys.readouterr().err
    cfg = write_cfg(tmp_path, [shot(code="import sys;print('boom');sys.exit(3)", expect_exit=3)])
    assert main(["build", str(cfg)]) == 0


def test_check_ignores_working_directory_paths(tmp_path):
    code = "import os;print(os.getcwd())"
    cfg = write_cfg(tmp_path, [shot(code=code)])
    main(["build", str(cfg)])
    assert str(tmp_path) not in (tmp_path / "out.svg").read_text()
    assert main(["check", str(cfg)]) == 0


def test_run_subcommand_writes_svg(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert main(["run", "-o", "docs/a.svg", "--title", "T", "--", PY, "-c", "print('hi')"]) == 0
    svg = (tmp_path / "docs" / "a.svg").read_text()
    assert "hi" in svg and ">T<" in svg


def test_run_requires_a_command(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["run", "-o", "a.svg"]) == 2


def test_render_subcommand_reads_stdin_and_file(tmp_path, monkeypatch):
    import io
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO("\x1b[32mfrom stdin\x1b[0m\n"))
    assert main(["render", "-o", "a.svg", "--show", "tool --x"]) == 0
    assert "from stdin" in Path("a.svg").read_text()
    Path("t.txt").write_text("from file\n")
    assert main(["render", "-o", "b.svg", "--show", "tool", "--file", "t.txt"]) == 0
    assert "from file" in Path("b.svg").read_text()


def test_shipped_screenshots_are_up_to_date():
    root = Path(__file__).resolve().parents[1]
    assert main(["check", str(root / "readme-shots.json")]) == 0


def test_check_diff_prints_changed_lines(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot(code="print('same');print('old line')")])
    main(["build", str(cfg)])
    write_cfg(tmp_path, [shot(code="print('same');print('new line')")])
    assert main(["check", "--diff", str(cfg)]) == 1
    out = capsys.readouterr().out
    assert "-old line" in out and "+new line" in out
    assert "-same" not in out and "+same" not in out
    assert main(["check", str(cfg)]) == 1
    assert "-old line" not in capsys.readouterr().out  # diff only when asked


def test_check_diff_style_only_change(tmp_path, capsys):
    cfg = write_cfg(tmp_path, [shot(code="print('x')")])
    main(["build", str(cfg)])
    write_cfg(tmp_path, [shot(code="print('\\x1b[31mx\\x1b[0m')")])
    assert main(["check", "--diff", str(cfg)]) == 1
    assert "only colour or style" in capsys.readouterr().out


def test_action_and_hook_files_point_at_real_commands():
    root = Path(__file__).resolve().parents[1]
    action = (root / "action.yml").read_text(encoding="utf-8")
    assert "using: composite" in action and "-m readme_shots" in action and "--diff" in action
    hook = (root / ".pre-commit-hooks.yaml").read_text(encoding="utf-8")
    assert "- id: readme-shots-check" in hook and "entry: readme-shots check" in hook
